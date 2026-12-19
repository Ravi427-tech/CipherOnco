import logging
import re
from typing import Any, Dict

import requests
from fastapi import HTTPException, status

from backend.app.core.config import settings
from backend.app.db.database import get_connection
from backend.app.core.auth import issue_access_token

logger = logging.getLogger(__name__)
TWILIO_VERIFY_URL = "https://verify.twilio.com/v2/Services/{service_sid}"
DEMO_PATIENT_PHONE = "+15550192834"
DEMO_PATIENT_OTP = "123456"
DEMO_DOCTOR_PHONE = "+15552345678"
DEMO_DOCTOR_OTP = "654321"


def normalize_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", phone)
    return f"+{digits}" if digits else ""


def _find_account(phone: str, role: str) -> Dict[str, Any]:
    connection = get_connection()
    try:
        cursor = connection.cursor()
        if role == "patient":
            rows = cursor.execute("SELECT * FROM patients").fetchall()
            for row in rows:
                if normalize_phone(row["contact"] or "") == phone:
                    return {
                        "role": "patient",
                        "userId": row["patient_id"],
                        "fullName": row["full_name"],
                        "phone": phone,
                        "age": row["age"],
                        "gender": row["gender"],
                        "bloodGroup": row["blood_group"],
                        "diagnosis": row["diagnosis_history"],
                        "allergies": row["allergies"],
                        "medicalHistory": row["medical_history"],
                        "medications": row["medications"],
                    }
        else:
            rows = cursor.execute("SELECT * FROM doctors").fetchall()
            for row in rows:
                if normalize_phone(row["contact"] or "") == phone:
                    return {
                        "role": "doctor",
                        "userId": row["doctor_id"],
                        "fullName": row["full_name"],
                        "phone": phone,
                        "specialty": row["specialty"],
                        "organization": row["hospital"],
                    }
    finally:
        connection.close()

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"No {role} profile is linked to this phone number.",
    )


def _twilio_credentials():
    if not all((settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN, settings.TWILIO_VERIFY_SERVICE_SID)):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="SMS OTP is not configured. Add TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, and TWILIO_VERIFY_SERVICE_SID to the project .env file, then restart the backend.",
        )
    return settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN, settings.TWILIO_VERIFY_SERVICE_SID


def _twilio_post(url: str, credentials, data: Dict[str, str]):
    try:
        response = requests.post(url, auth=(credentials[0], credentials[1]), data=data, timeout=15)
    except requests.Timeout as error:
        logger.warning("Twilio Verify request timed out")
        raise HTTPException(status_code=504, detail="SMS verification provider timed out. Please try again.") from error
    except requests.RequestException as error:
        logger.error("Twilio Verify request failed: %s", error.__class__.__name__)
        raise HTTPException(status_code=502, detail="Could not reach the SMS verification provider.") from error

    if not response.ok:
        logger.error("Twilio Verify returned HTTP %s", response.status_code)
        if response.status_code in (401, 403):
            detail = "SMS provider credentials were rejected. Check the Twilio account and Verify service settings."
            code = status.HTTP_503_SERVICE_UNAVAILABLE
        else:
            detail = "The SMS provider could not process this request. Check the phone number and Verify service configuration."
            code = status.HTTP_502_BAD_GATEWAY
        raise HTTPException(status_code=code, detail=detail)

    try:
        return response.json()
    except ValueError as error:
        logger.error("Twilio Verify returned invalid JSON")
        raise HTTPException(status_code=502, detail="SMS verification provider returned an invalid response.") from error


def request_phone_otp(phone_input: str, role: str) -> Dict[str, Any]:
    phone = normalize_phone(phone_input)
    _find_account(phone, role)
    if (
        (role == "patient" and phone == DEMO_PATIENT_PHONE)
        or (role == "doctor" and phone == DEMO_DOCTOR_PHONE)
    ):
        demo_code = DEMO_PATIENT_OTP if role == "patient" else DEMO_DOCTOR_OTP
        return {
            "message": "Demo OTP ready. No SMS was sent.",
            "phone": phone,
            "demo": True,
            "demo_code": demo_code,
        }

    account_sid, auth_token, service_sid = _twilio_credentials()
    result = _twilio_post(
        f"{TWILIO_VERIFY_URL.format(service_sid=service_sid)}/Verifications",
        (account_sid, auth_token, service_sid),
        {"To": phone, "Channel": "sms"},
    )
    if result.get("status") not in ("pending", "approved"):
        logger.error("Twilio Verify returned unexpected verification status")
        raise HTTPException(status_code=502, detail="SMS provider did not accept the OTP request.")
    return {"message": "OTP sent by SMS.", "phone": phone}


def verify_phone_otp(phone_input: str, role: str, code: str) -> Dict[str, Any]:
    phone = normalize_phone(phone_input)
    account = _find_account(phone, role)
    is_demo_patient = role == "patient" and phone == DEMO_PATIENT_PHONE
    is_demo_doctor = role == "doctor" and phone == DEMO_DOCTOR_PHONE
    if is_demo_patient or is_demo_doctor:
        expected_code = DEMO_PATIENT_OTP if is_demo_patient else DEMO_DOCTOR_OTP
        if code != expected_code:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="The demo OTP is incorrect.")
        account["otpVerified"] = True
        account["demoAccount"] = True
        account.update(issue_access_token(account["userId"], account["role"], phone))
        return account

    account_sid, auth_token, service_sid = _twilio_credentials()
    result = _twilio_post(
        f"{TWILIO_VERIFY_URL.format(service_sid=service_sid)}/VerificationCheck",
        (account_sid, auth_token, service_sid),
        {"To": phone, "Code": code},
    )
    if result.get("status") != "approved":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="The OTP is invalid or expired.")
    account["otpVerified"] = True
    account.update(issue_access_token(account["userId"], account["role"], phone))
    return account
