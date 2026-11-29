from urllib.parse import parse_qs, urlencode, urlparse
from firebase_admin import auth
from fastapi import HTTPException, status
from app.core.config import settings
from app.services.firebase import init_firebase
from app.services.email_service import send_html_email
from app.services.email_templates import build_auth_email


def _rewrite_action_link(firebase_link: str, default_mode: str) -> str:
    qs = parse_qs(urlparse(firebase_link).query)
    oob_code = (qs.get("oobCode") or [""])[0]
    mode = (qs.get("mode") or [default_mode])[0]
    if not oob_code:
        return firebase_link
    base = settings.AUTH_ACTION_BASE_URL.rstrip("/")
    return f"{base}?{urlencode({'mode': mode, 'oobCode': oob_code})}"


async def send_password_reset_action(email: str) -> str:
    init_firebase()
    try:
        raw_link = auth.generate_password_reset_link(email)
    except auth.UserNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No account found with this email")
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unable to generate reset link: {e}")

    custom_link = _rewrite_action_link(raw_link, "resetPassword")
    subject, html, text = build_auth_email("resetPassword", custom_link)
    await send_html_email(email, subject, html, text)
    return custom_link


async def send_verify_email_action(email: str) -> str:
    init_firebase()
    try:
        raw_link = auth.generate_email_verification_link(email)
    except auth.UserNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No account found with this email")
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unable to generate verification link: {e}")

    custom_link = _rewrite_action_link(raw_link, "verifyEmail")
    subject, html, text = build_auth_email("verifyEmail", custom_link)
    await send_html_email(email, subject, html, text)
    return custom_link


async def send_change_email_action(current_email: str, new_email: str) -> str:
    init_firebase()
    try:
        raw_link = auth.generate_verify_and_change_email_link(current_email, new_email)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unable to generate email change link: {e}")

    custom_link = _rewrite_action_link(raw_link, "verifyAndChangeEmail")
    subject, html, text = build_auth_email("verifyAndChangeEmail", custom_link)
    await send_html_email(new_email, subject, html, text)
    return custom_link


async def send_mfa_enrollment_notice(email: str, factor_name: str = "Two-Factor Authentication") -> None:
    note = f"Enrolled method: <strong>{factor_name}</strong>."
    subject, html, text = build_auth_email("mfaNotice", f"{settings.AUTH_ACTION_BASE_URL.rsplit('/auth/action', 1)[0]}/login", note)
    await send_html_email(email, subject, html, text)
