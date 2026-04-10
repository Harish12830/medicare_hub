"""
otp_service.py — Real-time OTP via Gmail SMTP
"""

import os, random, string, smtplib, logging
from datetime import datetime, timedelta, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from sqlalchemy.orm import Session
import models

logger = logging.getLogger("medicore.otp")

# ─── UPDATE THESE WITH YOUR GMAIL CREDENTIALS ─────────────────────────────────
SENDER_EMAIL = "praveenm978927@gmail.com"       # ← your Gmail address
SENDER_PASS  = "qvzp bxva hsll ftct"        # ← Gmail App Password (16 chars)
# To get App Password: Gmail → Settings → Security → 2-Step Verification → App Passwords
# ──────────────────────────────────────────────────────────────────────────────

OTP_EXPIRE_MINUTES = 5


def generate_otp() -> str:
    return "".join(random.choices(string.digits, k=6))


def create_otp(db: Session, user_id: int) -> str:
    # Delete old unused OTPs for this user
    db.query(models.OTP).filter(
        models.OTP.user_id == user_id,
        models.OTP.used    == False
    ).delete()
    db.commit()

    code   = generate_otp()
    record = models.OTP(
        user_id    = user_id,
        otp_code   = code,
        purpose    = "login",
        used       = False,
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=OTP_EXPIRE_MINUTES),
    )
    db.add(record)
    db.commit()
    logger.info(f"OTP created | user_id={user_id}")
    return code


def verify_otp(db: Session, user_id: int, code: str) -> bool:
    record = db.query(models.OTP).filter(
        models.OTP.user_id  == user_id,
        models.OTP.otp_code == code.strip(),
        models.OTP.used     == False,
    ).first()

    if not record:
        logger.warning(f"OTP not found | user_id={user_id}")
        return False

    # Check expiry
    exp = record.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        logger.warning(f"OTP expired | user_id={user_id}")
        return False

    record.used = True
    db.commit()
    logger.info(f"OTP verified | user_id={user_id}")
    return True


def send_otp_email(to_email: str, full_name: str, otp_code: str, role: str) -> tuple:
    """Send OTP to email via Gmail SMTP. Returns (success: bool, error: str)."""

    role_icon = {"doctor":"🩺", "pharmacist":"💊"}.get(role, "👤")

    html = f"""<!DOCTYPE html>
<html><body style="margin:0;padding:0;background:#f4f7ff;font-family:'Segoe UI',Arial,sans-serif">
<div style="max-width:460px;margin:32px auto;background:#fff;border-radius:18px;overflow:hidden;box-shadow:0 4px 24px rgba(24,73,245,.1)">
  <div style="background:linear-gradient(135deg,#1849f5,#0f35cc);padding:28px;text-align:center">
    <div style="font-size:40px">{role_icon}</div>
    <div style="color:#fff;font-size:20px;font-weight:800;margin-top:8px">MediCore Login OTP</div>
    <div style="color:rgba(255,255,255,.7);font-size:13px;margin-top:4px">{role.capitalize()} Portal</div>
  </div>
  <div style="padding:30px">
    <p style="font-size:15px;color:#0d1440;margin-bottom:6px">Hello <strong>{full_name}</strong> 👋</p>
    <p style="font-size:13px;color:#6170a0;margin-bottom:22px">Your one-time login code. Expires in <strong>{OTP_EXPIRE_MINUTES} minutes</strong>.</p>
    <div style="background:#f4f7ff;border:2px dashed #c7d4fd;border-radius:14px;padding:22px;text-align:center;margin-bottom:22px">
      <div style="font-size:44px;font-weight:900;letter-spacing:14px;color:#1849f5;font-family:monospace">{otp_code}</div>
      <div style="font-size:11px;color:#9aa3c2;margin-top:6px">Valid for {OTP_EXPIRE_MINUTES} minutes only</div>
    </div>
    <div style="background:#fff5f5;border:1px solid #fecaca;border-radius:10px;padding:11px 14px;font-size:12px;color:#e53e3e">
      ⚠ Never share this OTP. MediCore staff will never ask for it.
    </div>
  </div>
  <div style="background:#f8faff;border-top:1px solid #dde4f7;padding:12px;font-size:11px;color:#9aa3c2;text-align:center">
    MediCore Hospital System
  </div>
</div></body></html>"""

    try:
        msg            = MIMEMultipart("alternative")
        msg["Subject"] = f"🔐 Your MediCore OTP: {otp_code}"
        msg["From"]    = SENDER_EMAIL
        msg["To"]      = to_email
        msg.attach(MIMEText(html, "html"))

        with smtplib.SMTP("smtp.gmail.com", 587, timeout=10) as server:
            server.ehlo()
            server.starttls()
            server.login(SENDER_EMAIL, SENDER_PASS.replace(" ", ""))
            server.sendmail(SENDER_EMAIL, to_email, msg.as_string())

        logger.info(f"OTP email sent ✓ | to={to_email!r}")
        return True, ""

    except smtplib.SMTPAuthenticationError:
        logger.error("Gmail auth failed")
        return False, "Gmail App Password is invalid. Go to myaccount.google.com/apppasswords"
    except Exception as e:
        logger.error(f"OTP email failed | {e}")
        return False, str(e)