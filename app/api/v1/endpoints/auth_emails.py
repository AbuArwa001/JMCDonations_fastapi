from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr
from app.api.deps import get_current_user
from app.models.users import User
from app.schemas.common import MessageResponse
from app.services.firebase_email_actions import (
    send_password_reset_action,
    send_verify_email_action,
    send_change_email_action,
    send_mfa_enrollment_notice,
)

router = APIRouter()


class EmailPayload(BaseModel):
    email: EmailStr


class ChangeEmailPayload(BaseModel):
    new_email: EmailStr


class MfaNoticePayload(BaseModel):
    factor_name: str = "Two-Factor Authentication"


@router.post("/password-reset", response_model=MessageResponse)
@router.post("/password-reset/", response_model=MessageResponse)
async def request_password_reset(payload: EmailPayload):
    try:
        await send_password_reset_action(payload.email)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Email delivery failed: {e}")
    return MessageResponse(message="Password reset email sent successfully")


@router.post("/verify-email", response_model=MessageResponse)
@router.post("/verify-email/", response_model=MessageResponse)
async def request_email_verification(current_user: User = Depends(get_current_user)):
    await send_verify_email_action(current_user.email)
    return MessageResponse(message="Verification email sent successfully")


@router.post("/verify-email-signup", response_model=MessageResponse)
@router.post("/verify-email-signup/", response_model=MessageResponse, include_in_schema=False)
async def request_signup_email_verification(payload: EmailPayload):
    await send_verify_email_action(payload.email)
    return MessageResponse(message="Verification email sent successfully")


@router.post("/change-email-link", response_model=MessageResponse)
@router.post("/change-email-link/", response_model=MessageResponse)
async def request_email_change_link(payload: ChangeEmailPayload, current_user: User = Depends(get_current_user)):
    await send_change_email_action(current_user.email, payload.new_email)
    return MessageResponse(message="Email change confirmation link sent successfully")


@router.post("/mfa-notice", response_model=MessageResponse)
@router.post("/mfa-notice/", response_model=MessageResponse)
async def request_mfa_notice(payload: MfaNoticePayload, current_user: User = Depends(get_current_user)):
    await send_mfa_enrollment_notice(current_user.email, payload.factor_name)
    return MessageResponse(message="Multi-factor enrollment notification sent")
