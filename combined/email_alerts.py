import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from datetime import date
from sqlalchemy.orm import Session
import models

# ─── Email Configuration — fill these in ──────────────────────────────────────
SENDER_EMAIL   = "praveenm978927@gmail.com"      # your Gmail
SENDER_PASS    = "qvzp bxva hsll ftct"            # Gmail App Password
RECEIVER_EMAIL = "praveenrithick2714@gmail.com"  # pharmacist email


def get_alert_medicines(db: Session):
    all_meds = db.query(models.Medicine).all()
    today    = date.today()
    out_of_stock = [m for m in all_meds if m.stock == 0]
    low_stock    = [m for m in all_meds if 0 < m.stock <= 50]
    expired      = [m for m in all_meds if m.expiry_date and m.expiry_date < today]
    return out_of_stock, low_stock, expired


def build_email_html(out_of_stock, low_stock, expired) -> str:
    def rows(meds, color, icon):
        if not meds:
            return '<tr><td colspan="4" style="text-align:center;color:#94a3b8;font-style:italic;padding:12px">None</td></tr>'
        r = ""
        for m in meds:
            exp = str(m.expiry_date) if m.expiry_date else "—"
            r += f'<tr style="border-bottom:1px solid #f1f5fe"><td style="padding:10px 14px;font-weight:600">{icon} {m.name}</td><td style="padding:10px 14px;color:#6b7a99">{m.category or "General"}</td><td style="padding:10px 14px;font-weight:700;color:{color}">{m.stock} units</td><td style="padding:10px 14px;color:#6b7a99">{exp}</td></tr>'
        return r

    total = len(out_of_stock) + len(low_stock) + len(expired)
    today_str = date.today().strftime("%d %B %Y")

    return f"""<!DOCTYPE html><html><body style="margin:0;padding:0;background:#f0f6ff;font-family:'Segoe UI',Arial,sans-serif">
<div style="max-width:640px;margin:32px auto;background:#fff;border-radius:16px;overflow:hidden;box-shadow:0 4px 24px rgba(26,110,245,.1)">
  <div style="background:linear-gradient(135deg,#1a6ef5,#1558d6);padding:28px 32px">
    <div style="font-size:28px">💊</div>
    <div style="color:#fff;font-size:22px;font-weight:800">MediCore Pharmacy</div>
    <div style="color:rgba(255,255,255,.75);font-size:14px;margin-top:4px">Automated Alert — {today_str}</div>
  </div>
  <div style="background:#fff5f5;border-left:4px solid #ef4444;padding:16px 32px">
    <span style="font-size:24px">🚨</span>
    <strong style="color:#ef4444">{total} medicine{'s require' if total!=1 else ' requires'} attention</strong>
    <div style="font-size:13px;color:#6b7a99;margin-top:2px">{len(out_of_stock)} out of stock · {len(low_stock)} low stock · {len(expired)} expired</div>
  </div>
  <div style="padding:24px 32px">
    <div style="font-size:15px;font-weight:800;color:#ef4444;margin-bottom:10px;padding-bottom:8px;border-bottom:2px solid #fecaca">🚫 Out of Stock ({len(out_of_stock)})</div>
    <table style="width:100%;border-collapse:collapse;font-size:13px;margin-bottom:24px"><tbody>{rows(out_of_stock,'#ef4444','🚫')}</tbody></table>
    <div style="font-size:15px;font-weight:800;color:#f59e0b;margin-bottom:10px;padding-bottom:8px;border-bottom:2px solid #fde68a">⚠️ Low Stock ({len(low_stock)})</div>
    <table style="width:100%;border-collapse:collapse;font-size:13px;margin-bottom:24px"><tbody>{rows(low_stock,'#f59e0b','⚠️')}</tbody></table>
    <div style="font-size:15px;font-weight:800;color:#7c3aed;margin-bottom:10px;padding-bottom:8px;border-bottom:2px solid #c4b5fd">💀 Expired ({len(expired)})</div>
    <table style="width:100%;border-collapse:collapse;font-size:13px;margin-bottom:24px"><tbody>{rows(expired,'#7c3aed','💀')}</tbody></table>
    <div style="background:#e8f0fe;border-radius:10px;padding:16px;font-size:13px;color:#1a6ef5"><strong>Action Required:</strong> Please restock and remove expired medicines immediately.</div>
  </div>
  <div style="background:#f8faff;border-top:1px solid #d0e2ff;padding:16px 32px;font-size:12px;color:#94a3b8;text-align:center">
    Automated alert from <strong style="color:#1a6ef5">MediCore Hospital Management System</strong>
  </div>
</div></body></html>"""


def send_alert_email(db: Session) -> dict:
    out_of_stock, low_stock, expired = get_alert_medicines(db)
    total = len(out_of_stock) + len(low_stock) + len(expired)

    if total == 0:
        return {"sent": False, "reason": "No alerts — all medicines are OK", "total": 0}

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"🚨 MediCore Alert: {total} medicine{'s need' if total!=1 else ' needs'} attention — {date.today().strftime('%d %b %Y')}"
    msg["From"]    = SENDER_EMAIL
    msg["To"]      = RECEIVER_EMAIL
    msg.attach(MIMEText(build_email_html(out_of_stock, low_stock, expired), "html"))

    clean_pass = SENDER_PASS.replace(" ", "")  # remove spaces from App Password

    try:
        with smtplib.SMTP("smtp.gmail.com", 587, timeout=15) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(SENDER_EMAIL, clean_pass)
            server.sendmail(SENDER_EMAIL, RECEIVER_EMAIL, msg.as_string())
        return {
            "sent": True,
            "total": total,
            "out_of_stock": len(out_of_stock),
            "low_stock": len(low_stock),
            "expired": len(expired),
            "receiver": RECEIVER_EMAIL
        }
    except smtplib.SMTPAuthenticationError:
        raise Exception("Gmail authentication failed. Check your App Password.")
    except smtplib.SMTPException as e:
        raise Exception(f"SMTP error: {str(e)}")
    except Exception as e:
        raise Exception(f"Email failed: {str(e)}")