from pathlib import Path
from typing import Tuple
from app.services.email_template_copy import AUTH_EMAIL_COPY

_LOGO_PATH = Path(__file__).resolve().parent.parent / "assets" / "jmc_logo.png"
_FALLBACK_LOGO_URL = "https://donations.jamiamosque.co.ke/logo.png"


def build_auth_email(action_type: str, action_url: str, extra_note: str = "") -> Tuple[str, str, str]:
    c = AUTH_EMAIL_COPY.get(action_type, AUTH_EMAIL_COPY["resetPassword"])
    logo_src = "cid:jmc_logo" if _LOGO_PATH.exists() else _FALLBACK_LOGO_URL
    extra_html = (
        f'<div style="margin:0 0 20px;padding:12px 16px;background:#f8f6f1;border-radius:10px;'
        f'border:1px solid #e8e1d5;color:#334155;font-size:14px;line-height:1.6;">{extra_note}</div>'
        if extra_note else ""
    )

    html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"/><meta name="viewport" content="width=device-width,initial-scale=1.0"/></head>
<body style="margin:0;padding:0;background-color:#f4f1ea;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background-color:#f4f1ea;padding:36px 14px;">
<tr><td align="center">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:580px;background-color:#ffffff;border-radius:20px;overflow:hidden;border:1px solid #e6dfd2;box-shadow:0 12px 32px rgba(17,24,39,0.08);">
    <tr><td style="height:5px;background:linear-gradient(90deg,#9d7c3f,#e3b55c,#9d7c3f);background-color:#c99335;font-size:0;line-height:0;">&nbsp;</td></tr>
    <tr><td style="background-color:#111827;background-image:linear-gradient(160deg,#161f30 0%,#0d131f 100%);padding:34px 32px 28px;text-align:center;border-bottom:2px solid #c99335;">
      <table role="presentation" cellpadding="0" cellspacing="0" style="margin:0 auto 14px;">
        <tr><td style="width:74px;height:74px;border-radius:50%;background-color:#ffffff;border:2px solid #c99335;text-align:center;vertical-align:middle;padding:6px;">
          <img src="{logo_src}" alt="Jamia Mosque Committee" width="58" height="58" style="display:block;margin:0 auto;border-radius:50%;object-fit:contain;"/>
        </td></tr>
      </table>
      <div style="color:#e5c278;font-size:12px;letter-spacing:0.5px;margin-bottom:4px;" dir="rtl">&#1604;&#1580;&#1606;&#1577; &#1605;&#1587;&#1580;&#1583; &#1575;&#1604;&#1580;&#1575;&#1605;&#1593; &bull; &#1606;&#1610;&#1585;&#1608;&#1576;&#1610;</div>
      <div style="color:#c99335;font-size:10.5px;font-weight:700;letter-spacing:2.4px;text-transform:uppercase;">Jamia Mosque Committee &bull; Nairobi</div>
      <h1 style="color:#ffffff;font-size:24px;font-weight:700;margin:14px 0 10px;font-family:Georgia,'Times New Roman',serif;letter-spacing:-0.2px;">{c['heading']}</h1>
      <span style="display:inline-block;padding:4px 12px;border-radius:20px;background-color:rgba(201,147,53,0.18);border:1px solid rgba(201,147,53,0.45);color:#f3d285;font-size:10px;font-weight:700;letter-spacing:1.6px;">{c['badge']}</span>
    </td></tr>
    <tr><td style="padding:34px 34px 28px;">
      <p style="color:#0f172a;font-size:16px;font-weight:700;margin:0 0 14px;">Assalamu Alaikum Warahmatullahi Wabarakatuh,</p>
      <p style="color:#334155;font-size:14.5px;line-height:1.7;margin:0 0 22px;">{c['body']}</p>
      {extra_html}
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:26px 0 28px;">
        <tr><td align="center">
          <a href="{action_url}" style="display:inline-block;background-color:#c99335;background-image:linear-gradient(135deg,#dfb054 0%,#b88224 100%);color:#13100e;text-decoration:none;font-weight:800;font-size:14.5px;letter-spacing:0.3px;padding:15px 34px;border-radius:12px;box-shadow:0 6px 18px rgba(201,147,53,0.32);">{c['cta']} &rarr;</a>
        </td></tr>
      </table>
      <div style="background-color:#faf8f4;border:1px solid #ece5d8;border-radius:12px;padding:14px 16px;margin:0 0 22px;">
        <div style="color:#64748b;font-size:11.5px;font-weight:600;margin-bottom:6px;">Button not working? Copy and paste this secure link into your browser:</div>
        <a href="{action_url}" style="color:#996515;font-size:12px;line-height:1.5;word-break:break-all;text-decoration:underline;">{action_url}</a>
      </div>
      <div style="border-left:3px solid #c99335;background-color:#fdfbf7;padding:12px 14px;border-radius:0 10px 10px 0;">
        <p style="color:#475569;font-size:12.5px;line-height:1.6;margin:0;"><strong style="color:#1e293b;">Security Notice:</strong> {c['footnote']}</p>
      </div>
    </td></tr>
    <tr><td style="background-color:#f8f6f1;padding:22px 28px;text-align:center;border-top:1px solid #ece5d8;">
      <div style="color:#9d7c3f;font-size:14px;font-weight:700;margin-bottom:6px;" dir="rtl">&#1580;&#1614;&#1586;&#1614;&#1575;&#1603;&#1615;&#1605;&#1615; &#1575;&#1604;&#1604;&#1614;&#1617;&#1607;&#1615; &#1582;&#1614;&#1610;&#1618;&#1585;&#1611;&#1575;</div>
      <div style="color:#475569;font-size:11.5px;font-weight:600;margin-bottom:4px;">Jamia Mosque Committee &bull; Registered Charitable Trust</div>
      <div style="color:#94a3b8;font-size:11px;line-height:1.5;">Jamia Plaza, Kigali Road &bull; P.O. Box 40620-00100 Nairobi, Kenya<br/>
        <a href="https://donations.jamiamosque.co.ke" style="color:#9d7c3f;text-decoration:none;">donations.jamiamosque.co.ke</a> &bull;
        <a href="mailto:support@jamiamosque.co.ke" style="color:#9d7c3f;text-decoration:none;">support@jamiamosque.co.ke</a>
      </div>
    </td></tr>
  </table>
</td></tr></table>
</body></html>"""

    text = f"JAMIA MOSQUE COMMITTEE - {c['heading']}\n\nAssalamu Alaikum,\n\n{c['body']}\n\n{action_url}\n\n{c['footnote']}\n\nJamia Mosque Committee | Nairobi, Kenya"
    return c["subject"], html, text
