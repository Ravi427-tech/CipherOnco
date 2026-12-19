import base64
import hashlib
import hmac
import json
import time
import uuid
from typing import Any, Dict, Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.app.core.config import settings
from backend.app.db.database import get_connection

bearer_scheme = HTTPBearer(auto_error=False)


def _encode_segment(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def issue_access_token(user_id: str, role: str, phone: str) -> Dict[str, Any]:
    issued_at = int(time.time())
    expires_at = issued_at + settings.ACCESS_TOKEN_TTL_SECONDS
    session_id = uuid.uuid4().hex
    header = {"alg": "HS256", "typ": "JWT"}
    claims = {
        "sub": user_id,
        "role": role,
        "phone": phone,
        "iat": issued_at,
        "exp": expires_at,
        "jti": session_id,
    }
    message = ".".join((
        _encode_segment(json.dumps(header, separators=(",", ":")).encode("utf-8")),
        _encode_segment(json.dumps(claims, separators=(",", ":")).encode("utf-8")),
    ))
    signature = hmac.new(
        settings.ACCESS_TOKEN_SECRET.encode("utf-8"),
        message.encode("ascii"),
        hashlib.sha256,
    ).digest()
    connection = get_connection()
    try:
        connection.execute(
            "INSERT INTO access_sessions (session_id, user_id, role, expires_at) VALUES (?, ?, ?, ?)",
            (session_id, user_id, role, expires_at),
        )
        connection.commit()
    finally:
        connection.close()

    return {
        "access_token": f"{message}.{_encode_segment(signature)}",
        "token_type": "bearer",
        "expires_at": expires_at,
    }


def _decode_access_token(token: str) -> Dict[str, Any]:
    try:
        header_segment, payload_segment, signature_segment = token.split(".")
        message = f"{header_segment}.{payload_segment}"
        expected = hmac.new(
            settings.ACCESS_TOKEN_SECRET.encode("utf-8"),
            message.encode("ascii"),
            hashlib.sha256,
        ).digest()
        padding = "=" * (-len(signature_segment) % 4)
        supplied = base64.urlsafe_b64decode(signature_segment + padding)
        if not hmac.compare_digest(expected, supplied):
            raise ValueError("Invalid signature")
        header = json.loads(base64.urlsafe_b64decode(header_segment + "=" * (-len(header_segment) % 4)))
        claims = json.loads(base64.urlsafe_b64decode(payload_segment + "=" * (-len(payload_segment) % 4)))
        if header != {"alg": "HS256", "typ": "JWT"}:
            raise ValueError("Unsupported token algorithm")
        if (
            not isinstance(claims.get("sub"), str)
            or claims.get("role") not in {"patient", "doctor"}
            or not isinstance(claims.get("jti"), str)
        ):
            raise ValueError("Invalid token claims")
        if not isinstance(claims.get("exp"), int) or claims["exp"] <= int(time.time()):
            raise ValueError("Expired token")
        return claims
    except (ValueError, TypeError, KeyError, json.JSONDecodeError) as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session is invalid or expired. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from error


async def get_current_account(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> Dict[str, Any]:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sign in is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    claims = _decode_access_token(credentials.credentials)
    connection = get_connection()
    try:
        active_session = connection.execute(
            """
            SELECT 1 FROM access_sessions
            WHERE session_id = ? AND user_id = ? AND role = ?
              AND expires_at > ? AND revoked_at IS NULL
            """,
            (claims["jti"], claims["sub"], claims["role"], int(time.time())),
        ).fetchone()
    finally:
        connection.close()
    if active_session is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has expired or has been signed out. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return claims


def require_roles(*roles: str):
    async def dependency(account: Dict[str, Any] = Depends(get_current_account)) -> Dict[str, Any]:
        if account["role"] not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This action is not permitted for your account.")
        return account

    return dependency


def require_patient_access(patient_id: str, account: Dict[str, Any]) -> None:
    if account["role"] == "patient" and account["sub"] != patient_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only access your own patient record.")


def require_patient_session(account: Dict[str, Any], patient_id: str) -> None:
    if account["role"] != "patient" or account["sub"] != patient_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This action is only available to the matching patient account.")


def revoke_access_session(session_id: str) -> None:
    connection = get_connection()
    try:
        connection.execute(
            "UPDATE access_sessions SET revoked_at = CURRENT_TIMESTAMP WHERE session_id = ? AND revoked_at IS NULL",
            (session_id,),
        )
        connection.commit()
    finally:
        connection.close()
