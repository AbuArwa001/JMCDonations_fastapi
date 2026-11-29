from typing import Tuple

_TEMPLATES = {
    "resetPassword": (
        "Reset Your Jamia Mosque Account Password",
        "Password Reset Request",
        "We received a request to reset the password for your Jamia Mosque account. Click the button below to choose a new password.",
        "Reset Password",
        "If you did not request a password reset, you can safely ignore this email.",
    ),
    "verifyEmail": (
        "Verify Your Jamia Mosque Email Address",
        "Email Address Verification",
        "Thank you for joining Jamia Mosque Committee. Please confirm your email address by clicking the button below.",
        "Verify Email Address",
        "If you did not create this account, no further action is required.",
    ),
    "verifyAndChangeEmail": (
        "Confirm Your New Jamia Mosque Email Address",
        "Confirm Email Address Change",
        "We received a request to update your Jamia Mosque account email to this address. Click below to verify and complete the change.",
        "Confirm New Email",
        "If you did not request this email change, please ignore this message and secure your account.",
    ),
    "mfaNotice": (
        "Security Alert: Multi-Factor Authentication Updated",
        "Multi-Factor Enrollment Notice",
        "A new multi-factor authentication method was added to your Jamia Mosque account. If this was you, no action is needed.",
        "Review Account Security",
        "If you did not authorize this change, please reset your password immediately or contact support@jamiamosque.co.ke.",
    ),
}


def build_auth_email(action_type: str, action_url: str, extra_note: str = "") -> Tuple[str, str, str]:
    subject, heading, body, cta, footnote = _TEMPLATES.get(action_type, _TEMPLATES["resetPassword"])
    extra_html = f"<p style='color:#4b5563;font-size:14px;margin:0 0 18px;'>{extra_note}</p>" if extra_note else ""

    html = f"""<!DOCTYPE html>
<html><body style="margin:0;padding:0;background:#f8fafc;font-family:Arial,Helvetica,sans-serif;">
<table width="100%" cellpadding="0" cellspacing="0" style="padding:32px 16px;">
<tr><td align="center">
<table width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;background:#ffffff;border-radius:16px;overflow:hidden;border:1px solid #e5e7eb;">
  <tr><td style="background:#1a1512;padding:28px 32px;text-align:center;border-bottom:3px solid #c99335;">
    <div style="color:#c99335;font-size:11px;font-weight:bold;letter-spacing:2px;text-transform:uppercase;">Jamia Mosque Committee &bull; Nairobi</div>
    <h1 style="color:#ffffff;font-size:22px;margin:8px 0 0;font-family:Georgia,serif;">{heading}</h1>
  </td></tr>
  <tr><td style="padding:32px;">
    <p style="color:#1f2937;font-size:15px;line-height:1.6;margin:0 0 18px;">Assalamu Alaikum,</p>
    <p style="color:#374151;font-size:14px;line-height:1.6;margin:0 0 18px;">{body}</p>
    {extra_html}
    <div style="text-align:center;margin:28px 0;">
      <a href="{action_url}" style="display:inline-block;background:#c99335;color:#1a1512;text-decoration:none;font-weight:bold;font-size:14px;padding:14px 28px;border-radius:10px;">{cta}</a>
    </div>
    <p style="color:#6b7280;font-size:12px;line-height:1.5;margin:0 0 12px;">Or copy and paste this link into your browser:<br/>
      <a href="{action_url}" style="color:#996515;word-break:break-all;">{action_url}</a>
    </p>
    <hr style="border:none;border-top:1px solid #e5e7eb;margin:24px 0;"/>
    <p style="color:#6b7280;font-size:12px;line-height:1.5;margin:0;">{footnote}</p>
  </td></tr>
  <tr><td style="background:#f9fafb;padding:16px 32px;text-align:center;color:#9ca3af;font-size:11px;">
    Jamia Mosque Committee &bull; P.O. Box 40620-00100 Nairobi, Kenya &bull; support@jamiamosque.co.ke
  </td></tr>
</table>
</td></tr></table></body></html>"""

    text = f"{heading}\n\nAssalamu Alaikum,\n\n{body}\n\n{action_url}\n\n{footnote}"
    return subject, html, text
