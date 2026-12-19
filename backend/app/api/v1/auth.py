import re
from typing import Literal

from typing import Any, Dict
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator

from backend.app.services.auth_service import normalize_phone, request_phone_otp, verify_phone_otp
from backend.app.core.auth import get_current_account, revoke_access_session

router = APIRouter(prefix="/auth", tags=["Phone OTP Authentication"])


class PhoneOtpRequest(BaseModel):
    phone: str = Field(min_length=7, max_length=20)
    role: Literal["patient", "doctor"]

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, phone: str) -> str:
        normalized = normalize_phone(phone)
        if not re.fullmatch(r"\+[1-9]\d{7,14}", normalized):
            raise ValueError("Enter a valid phone number in international format, such as +15550192834.")
        return normalized


class PhoneOtpVerify(PhoneOtpRequest):
    code: str = Field(pattern=r"^\d{4,10}$")


@router.post("/request-otp")
async def send_otp(payload: PhoneOtpRequest):
    return request_phone_otp(payload.phone, payload.role)


@router.post("/verify-otp")
async def verify_otp(payload: PhoneOtpVerify):
    return verify_phone_otp(payload.phone, payload.role, payload.code)


@router.post("/logout")
async def logout(account: Dict[str, Any] = Depends(get_current_account)):
    revoke_access_session(account["jti"])
    return {"message": "Signed out."}
