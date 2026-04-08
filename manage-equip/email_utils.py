import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import os
from dotenv import load_dotenv

load_dotenv()  # Loads variables from .env into os.environ

# --- GMAIL CONFIGURATION ---
# IMPORTANT: Use an "App Password" NOT your regular Gmail password.
# Guide: https://support.google.com/accounts/answer/185833
GMAIL_USER = os.environ.get("GMAIL_USER", "")
GMAIL_PASS = os.environ.get("GMAIL_PASS", "")

SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587

def send_email(to_email: str, subject: str, html_content: str) -> bool:
    """
    Sends an HTML email using Gmail SMTP.
    Returns True on success, False on failure.
    """
    if not GMAIL_USER or not GMAIL_PASS:
        print(f"[EMAIL] Skipping email to {to_email}: Gmail credentials not configured.")
        return False

    if not to_email or "@" not in to_email:
        print(f"[EMAIL] Invalid recipient address: {to_email}")
        return False

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = f"MedicareHub <{GMAIL_USER}>"
        msg["To"] = to_email

        # Attach plain-text fallback first, then HTML
        plain_text = "Please view this email in an HTML-compatible email client."
        msg.attach(MIMEText(plain_text, "plain"))
        msg.attach(MIMEText(html_content, "html"))

        # Connect and send
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT, timeout=10) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(GMAIL_USER, GMAIL_PASS)
            server.sendmail(GMAIL_USER, to_email, msg.as_string())

        print(f"[EMAIL] Sent successfully to {to_email} | Subject: {subject}")
        return True

    except smtplib.SMTPAuthenticationError:
        print("[EMAIL] Authentication failed. Check your Gmail App Password.")
        return False
    except smtplib.SMTPRecipientsRefused:
        print(f"[EMAIL] Recipient refused: {to_email}")
        return False
    except smtplib.SMTPException as e:
        print(f"[EMAIL] SMTP error sending to {to_email}: {str(e)}")
        return False
    except Exception as e:
        print(f"[EMAIL] Unexpected error sending to {to_email}: {str(e)}")
        return False


# --- EMAIL TEMPLATES ---

def get_confirmation_template(doctor_name: str, equipment_name: str, date: str, start_time: str, end_time: str) -> str:
    return f"""
    <html>
    <body style="font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #f4f7f6; margin: 0; padding: 0;">
        <table width="100%" border="0" cellspacing="0" cellpadding="0" style="padding: 20px;">
            <tr>
                <td align="center">
                    <table width="600" border="0" cellspacing="0" cellpadding="0" style="background-color: #ffffff; border-radius: 12px; overflow: hidden; box-shadow: 0 4px 10px rgba(0,0,0,0.1);">
                        <tr>
                            <td style="background: linear-gradient(135deg, #0284c7 0%, #0ea5e9 100%); padding: 30px; text-align: center; color: #ffffff;">
                                <h1 style="margin: 0; font-size: 24px; font-weight: 600;">Booking Confirmed!</h1>
                                <p style="margin: 10px 0 0; opacity: 0.9;">MedicareHub Equipment Management</p>
                            </td>
                        </tr>
                        <tr>
                            <td style="padding: 40px; color: #334155;">
                                <p style="font-size: 16px; line-height: 1.6;">Dear Dr. {doctor_name},</p>
                                <p style="font-size: 16px; line-height: 1.6;">Your request for the following medical equipment has been <strong>successfully confirmed</strong>.</p>

                                <div style="background-color: #f1f5f9; border-radius: 8px; padding: 20px; margin: 25px 0;">
                                    <h2 style="margin: 0 0 15px; font-size: 18px; color: #0f172a;">Booking Details</h2>
                                    <table width="100%" border="0" cellspacing="0" cellpadding="5">
                                        <tr><td width="30%" style="font-weight: 600;">Equipment:</td><td>{equipment_name}</td></tr>
                                        <tr><td style="font-weight: 600;">Date:</td><td>{date}</td></tr>
                                        <tr><td style="font-weight: 600;">Time:</td><td>{start_time} - {end_time}</td></tr>
                                    </table>
                                </div>

                                <p style="font-size: 14px; color: #64748b; font-style: italic;">Please remember to sanitize the equipment before and after use. If you need to make changes, visit your dashboard.</p>

                                <div style="text-align: center; margin-top: 35px;">
                                    <a href="#" style="background-color: #0ea5e9; color: #ffffff; padding: 12px 25px; border-radius: 6px; text-decoration: none; font-weight: 600; font-size: 14px;">Visit Doctor Dashboard</a>
                                </div>
                            </td>
                        </tr>
                        <tr>
                            <td style="background-color: #f8fafc; padding: 20px; text-align: center; font-size: 12px; color: #94a3b8; border-top: 1px solid #e2e8f0;">
                                &copy; 2026 MedicareHub. All rights reserved.<br>
                                Secure Medical Resource Management System
                            </td>
                        </tr>
                    </table>
                </td>
            </tr>
        </table>
    </body>
    </html>
    """


def get_status_template(doctor_name: str, status: str, equipment_name: str, date: str, reason: str = None) -> str:
    color = "#10b981" if status == "Approved" else "#ef4444"
    title = f"Booking {status}"
    reason_html = f"<p style='font-size:15px;'><strong>Reason:</strong> {reason}</p>" if reason else ""

    return f"""
    <html>
    <body style="font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #f4f7f6; margin: 0; padding: 0;">
        <table width="100%" border="0" cellspacing="0" cellpadding="0" style="padding: 20px;">
            <tr>
                <td align="center">
                    <table width="600" border="0" cellspacing="0" cellpadding="0" style="background-color: #ffffff; border-radius: 12px; overflow: hidden; box-shadow: 0 4px 10px rgba(0,0,0,0.1);">
                        <tr>
                            <td style="background-color: {color}; padding: 30px; text-align: center; color: #ffffff;">
                                <h1 style="margin: 0; font-size: 24px; font-weight: 600;">{title}</h1>
                            </td>
                        </tr>
                        <tr>
                            <td style="padding: 40px; color: #334155;">
                                <p style="font-size: 16px;">Dear Dr. {doctor_name},</p>
                                <p style="font-size: 16px;">Your booking request for <strong>{equipment_name}</strong> on {date} has been <strong>{status.lower()}</strong> by the administrator.</p>
                                {reason_html}
                                <div style="text-align: center; margin-top: 35px;">
                                    <a href="#" style="background-color: {color}; color: #ffffff; padding: 12px 25px; border-radius: 6px; text-decoration: none; font-weight: 600; font-size: 14px;">View In Dashboard</a>
                                </div>
                            </td>
                        </tr>
                        <tr>
                            <td style="background-color: #f8fafc; padding: 20px; text-align: center; font-size: 12px; color: #94a3b8; border-top: 1px solid #e2e8f0;">
                                &copy; 2026 MedicareHub. All rights reserved.
                            </td>
                        </tr>
                    </table>
                </td>
            </tr>
        </table>
    </body>
    </html>
    """


def get_maintenance_template(equipment_name: str, current_hours: float, limit_hours: float, ward: str) -> str:
    return f"""
    <html>
    <body style="font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #fef2f2; margin: 0; padding: 0;">
        <table width="100%" border="0" cellspacing="0" cellpadding="0" style="padding: 20px;">
            <tr>
                <td align="center">
                    <table width="600" border="0" cellspacing="0" cellpadding="0" style="background-color: #ffffff; border-radius: 12px; overflow: hidden; border: 2px solid #ef4444;">
                        <tr>
                            <td style="background-color: #ef4444; padding: 25px; text-align: center; color: #ffffff;">
                                <h1 style="margin: 0; font-size: 22px; font-weight: 600;">⚠ Maintenance Alert</h1>
                            </td>
                        </tr>
                        <tr>
                            <td style="padding: 40px; color: #334155;">
                                <p style="font-size: 16px; font-weight: 600; color: #991b1b;">Urgent Action Required</p>
                                <p style="font-size: 16px;">The following equipment has reached its usage limit and requires immediate maintenance:</p>

                                <div style="background-color: #fff1f2; border-radius: 8px; padding: 20px; margin: 20px 0; border: 1px solid #fecaca;">
                                    <table width="100%" border="0" cellspacing="0" cellpadding="5">
                                        <tr><td width="40%" style="font-weight: 600;">Equipment:</td><td>{equipment_name}</td></tr>
                                        <tr><td style="font-weight: 600;">Location:</td><td>{ward}</td></tr>
                                        <tr><td style="font-weight: 600;">Current Usage:</td><td style="color: #ef4444; font-weight: 700;">{current_hours} hrs</td></tr>
                                        <tr><td style="font-weight: 600;">Maintenance Limit:</td><td>{limit_hours} hrs</td></tr>
                                    </table>
                                </div>

                                <div style="text-align: center; margin-top: 30px;">
                                    <a href="#" style="background-color: #ef4444; color: #ffffff; padding: 12px 25px; border-radius: 6px; text-decoration: none; font-weight: 600; font-size: 14px;">Approve Maintenance</a>
                                </div>
                            </td>
                        </tr>
                        <tr>
                            <td style="background-color: #f8fafc; padding: 20px; text-align: center; font-size: 12px; color: #94a3b8; border-top: 1px solid #e2e8f0;">
                                &copy; 2026 MedicareHub. All rights reserved.
                            </td>
                        </tr>
                    </table>
                </td>
            </tr>
        </table>
    </body>
    </html>
    """