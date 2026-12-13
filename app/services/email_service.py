import asyncio
import logging
import smtplib
from pathlib import Path
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr, formatdate, make_msgid
import httpx
from app.core.config import settings

logger = logging.getLogger(__name__)
_LOGO_PATH = Path(__file__).resolve().parent.parent / "assets" / "jmc_logo.png"
_PORTAL_LOGO_URL = "https://portal.jamiamosque.co.ke/logo.png"


async def _send_via_resend(to_email: str, subject: str, html_body: str, text_body: str) -> None:
    clean_html = html_body.replace("cid:jmc_logo", _PORTAL_LOGO_URL)
    payload = {
        "from": f"{settings.SMTP_FROM_NAME} <{settings.SMTP_FROM_EMAIL}>",
        "to": [to_email],
        "reply_to": settings.SMTP_FROM_EMAIL,
        "subject": subject,
        "html": clean_html,
        "text": text_body,
    }
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            "https://api.resend.com/emails",
            json=payload,
            headers={"Authorization": f"Bearer {settings.RESEND_API_KEY.strip()}"},
            timeout=20,
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"Resend API HTTP {resp.status_code}: {resp.text}")


def _send_smtp_sync(to_email: str, subject: str, html_body: str, text_body: str) -> None:
    if not settings.SMTP_HOST or not settings.SMTP_PASSWORD:
        raise RuntimeError("SMTP_HOST or SMTP_PASSWORD is not configured in .env")

    root = MIMEMultipart("related")
    root["Subject"] = subject
    root["From"] = formataddr((settings.SMTP_FROM_NAME, settings.SMTP_FROM_EMAIL))
    root["To"] = to_email
    root["Reply-To"] = settings.SMTP_FROM_EMAIL
    root["Date"] = formatdate(localtime=True)
    domain = settings.SMTP_FROM_EMAIL.split("@")[-1] if "@" in settings.SMTP_FROM_EMAIL else "jamiamosque.co.ke"
    root["Message-ID"] = make_msgid(domain=domain)

    alt = MIMEMultipart("alternative")
    alt.attach(MIMEText(text_body, "plain", "utf-8"))
    alt.attach(MIMEText(html_body, "html", "utf-8"))
    root.attach(alt)

    if _LOGO_PATH.exists() and "cid:jmc_logo" in html_body:
        with _LOGO_PATH.open("rb") as f:
            img = MIMEImage(f.read(), _subtype="png")
            img.add_header("Content-ID", "<jmc_logo>")
            img.add_header("Content-Disposition", "inline", filename="jmc_logo.png")
            root.attach(img)

    if settings.SMTP_PORT == 465:
        with smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=20) as server:
            server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            server.send_message(root, from_addr=settings.SMTP_FROM_EMAIL, to_addrs=[to_email])
    else:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=20) as server:
            server.ehlo()
            server.starttls()
            server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            server.send_message(root, from_addr=settings.SMTP_FROM_EMAIL, to_addrs=[to_email])


async def send_html_email(to_email: str, subject: str, html_body: str, text_body: str) -> None:
    if settings.RESEND_API_KEY and settings.RESEND_API_KEY.strip():
        await _send_via_resend(to_email, subject, html_body, text_body)
        logger.info("Sent branded email '%s' to %s via Resend", subject, to_email)
        return
    await asyncio.to_thread(_send_smtp_sync, to_email, subject, html_body, text_body)
    logger.info("Sent branded email '%s' to %s via SMTP", subject, to_email)
