import logging
import secrets
from typing import Optional, Tuple
from urllib.parse import parse_qs, urlencode, urlparse
from firebase_admin import auth
from app.services.firebase import init_firebase
from app.services.email_service import send_html_email
from app.services.email_templates import build_auth_email

logger = logging.getLogger(__name__)
RESET_BASE_URL = "https://donations.jamiamosque.co.ke/reset-password"


def ensure_firebase_user(
    email: str, full_name: Optional[str] = None, password: Optional[str] = None
) -> Optional[str]:
    try:
        init_firebase()
        try:
            fb_user = auth.get_user_by_email(email)
            if password:
                auth.update_user(fb_user.uid, password=password)
            return fb_user.uid
        except auth.UserNotFoundError:
            fb_user = auth.create_user(
                email=email,
                password=password or secrets.token_urlsafe(16),
                display_name=(full_name or email.split("@")[0])[:100],
                email_verified=True,
            )
            return fb_user.uid
    except Exception as exc:
        logger.warning("Firebase user sync skipped for %s: %s", email, exc)
        return None


def _build_portal_reset_url(firebase_link: str) -> str:
    qs = parse_qs(urlparse(firebase_link).query)
    oob_code = (qs.get("oobCode") or [""])[0]
    if not oob_code:
        return firebase_link
    return f"{RESET_BASE_URL}?{urlencode({'mode': 'resetPassword', 'oobCode': oob_code})}"


async def generate_staff_reset_link(
    email: str, full_name: Optional[str] = None, send_email: bool = True
) -> Tuple[str, Optional[str], bool]:
    uid = ensure_firebase_user(email, full_name=full_name)
    raw_link = auth.generate_password_reset_link(email)
    portal_link = _build_portal_reset_url(raw_link)
    email_sent = False
    if send_email:
        try:
            subject, html, text = build_auth_email("resetPassword", portal_link)
            await send_html_email(email, subject, html, text)
            email_sent = True
        except Exception as exc:
            logger.warning("Failed to send staff reset email to %s: %s", email, exc)
    return portal_link, uid, email_sent
