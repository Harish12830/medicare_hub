"""
email_service.py — MediCare Hub Email Notifications
=====================================================
Sends HTML emails via Gmail SMTP (or any SMTP server) for every
hospital event: admissions, discharges, vitals alerts, diagnoses,
prescriptions, medication administration, transfers, billing, and
custom admin broadcasts.

Setup (one-time):
    1. Enable 2-Step Verification on your Gmail account.
    2. Go to https://myaccount.google.com/apppasswords
    3. Generate an App Password for "Mail".
    4. Fill in EMAIL_CONFIG below (or use environment variables).

Environment variables (override EMAIL_CONFIG):
    SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS, EMAIL_FROM
"""

from __future__ import annotations

import os
import smtplib
import threading
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from datetime import datetime
from typing import Optional

# ── SMTP Configuration ────────────────────────────────────────
# Replace these values with your actual credentials.
# For Gmail: use an App Password (not your real password).
EMAIL_CONFIG = {
    "host":     os.getenv("SMTP_HOST", "smtp.gmail.com"),
    "port":     int(os.getenv("SMTP_PORT", "587")),
    "user":     os.getenv("SMTP_USER", "your_email@gmail.com"),      # ← change this
    "password": os.getenv("SMTP_PASS", "your_app_password_here"),    # ← change this
    "from":     os.getenv("EMAIL_FROM", "MediCare Hub <your_email@gmail.com>"),  # ← change this
}

# ── Brand colours ─────────────────────────────────────────────
BRAND_BLUE   = "#1a56db"
BRAND_RED    = "#dc2626"
BRAND_GREEN  = "#15803d"
BRAND_ORANGE = "#b45309"
BRAND_PURPLE = "#6d28d9"
BRAND_TEAL   = "#0891b2"


# ─────────────────────────────────────────────────────────────
# Core send helper
# ─────────────────────────────────────────────────────────────

def _send(to_email: str, subject: str, html_body: str) -> None:
    """Send one HTML email. Called in a background thread so it never blocks requests."""
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"]    = EMAIL_CONFIG["from"]
        msg["To"]      = to_email
        msg.attach(MIMEText(html_body, "html"))

        with smtplib.SMTP(EMAIL_CONFIG["host"], EMAIL_CONFIG["port"], timeout=10) as server:
            server.ehlo()
            server.starttls()
            server.login(EMAIL_CONFIG["user"], EMAIL_CONFIG["password"])
            server.sendmail(EMAIL_CONFIG["user"], to_email, msg.as_string())

        print(f"[EMAIL] ✓ Sent '{subject}' → {to_email}")
    except Exception as e:
        print(f"[EMAIL] ✗ Failed to send '{subject}' → {to_email}: {e}")


def send_email_async(to_email: str, subject: str, html_body: str) -> None:
    """Fire-and-forget: sends email in background thread."""
    if not to_email or "@" not in to_email:
        print(f"[EMAIL] Skipped — invalid address: '{to_email}'")
        return
    threading.Thread(target=_send, args=(to_email, subject, html_body), daemon=True).start()


# ─────────────────────────────────────────────────────────────
# HTML wrapper template
# ─────────────────────────────────────────────────────────────

def _wrap(accent: str, icon: str, headline: str, rows: list[tuple[str, str]], note: str = "") -> str:
    """
    Generates a clean, mobile-friendly HTML email.
    rows = list of (label, value) tuples shown in the info table.
    """
    rows_html = "".join(
        f"""<tr>
              <td style="padding:8px 12px;font-size:13px;color:#6b7280;
                         border-bottom:1px solid #f3f4f6;white-space:nowrap">{label}</td>
              <td style="padding:8px 12px;font-size:13px;color:#111827;
                         border-bottom:1px solid #f3f4f6;font-weight:600">{value}</td>
            </tr>"""
        for label, value in rows
    )
    note_html = (
        f'<p style="margin:16px 0 0;padding:12px 16px;background:#f9fafb;'
        f'border-left:4px solid {accent};border-radius:4px;'
        f'font-size:13px;color:#374151;white-space:pre-line">{note}</p>'
        if note else ""
    )
    year = datetime.now().year
    return f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"/><meta name="viewport" content="width=device-width,initial-scale=1.0"/>
<title>{headline}</title></head>
<body style="margin:0;padding:0;background:#f3f4f6;font-family:'Segoe UI',Arial,sans-serif">
  <table width="100%" cellpadding="0" cellspacing="0">
    <tr><td align="center" style="padding:32px 16px">
      <table width="560" cellpadding="0" cellspacing="0"
             style="background:#fff;border-radius:12px;
                    box-shadow:0 1px 4px rgba(0,0,0,.08);overflow:hidden;max-width:100%">

        <!-- Header -->
        <tr>
          <td style="background:{accent};padding:24px 28px">
            <table cellpadding="0" cellspacing="0">
              <tr>
                <td style="font-size:28px;vertical-align:middle;padding-right:12px">{icon}</td>
                <td>
                  <div style="color:#fff;font-size:11px;font-weight:600;
                               text-transform:uppercase;letter-spacing:.08em;opacity:.85">
                    MediCare Hub
                  </div>
                  <div style="color:#fff;font-size:18px;font-weight:700;margin-top:2px">
                    {headline}
                  </div>
                </td>
              </tr>
            </table>
          </td>
        </tr>

        <!-- Body -->
        <tr>
          <td style="padding:24px 28px">
            <table width="100%" cellpadding="0" cellspacing="0"
                   style="border:1px solid #e5e7eb;border-radius:8px;overflow:hidden">
              {rows_html}
            </table>
            {note_html}
          </td>
        </tr>

        <!-- Footer -->
        <tr>
          <td style="padding:16px 28px 24px;border-top:1px solid #f3f4f6;
                     font-size:11px;color:#9ca3af;text-align:center">
            This is an automated notification from MediCare Hub.<br/>
            Do not reply to this email. · &copy; {year} MediCare Hub
          </td>
        </tr>

      </table>
    </td></tr>
  </table>
</body>
</html>"""


# ─────────────────────────────────────────────────────────────
# 1. Patient Admission
# ─────────────────────────────────────────────────────────────

def email_patient_admitted(
    to_email: str,
    patient_name: str,
    patient_id: str,
    diagnosis: str,
    severity: str,
    ward: str,
    bed: Optional[str],
    doctor_name: str,
    nurse_name: str,
    waiting: bool,
) -> None:
    location = f"Waiting list for {ward}" if waiting else f"{ward} / {bed or '—'}"
    rows = [
        ("Patient ID",   patient_id),
        ("Diagnosis",    diagnosis),
        ("Severity",     severity.capitalize()),
        ("Location",     location),
        ("Doctor",       doctor_name),
        ("Nurse",        nurse_name),
        ("Admitted On",  datetime.now().strftime("%d %b %Y, %I:%M %p")),
    ]
    html = _wrap(
        accent=BRAND_BLUE, icon="🏥",
        headline=f"Patient Admitted — {patient_name}",
        rows=rows,
        note="The patient has been successfully admitted. Please follow the assigned care plan." if not waiting
             else "No beds available in the requested ward. Patient has been placed on the waiting list.",
    )
    send_email_async(to_email, f"[MediCare] Patient Admitted — {patient_name}", html)


# ─────────────────────────────────────────────────────────────
# 2. Patient Discharge
# ─────────────────────────────────────────────────────────────

def email_patient_discharged(
    to_email: str,
    patient_name: str,
    patient_id: str,
    diagnosis: str,
    discharge_date: str,
) -> None:
    rows = [
        ("Patient ID",      patient_id),
        ("Final Diagnosis",  diagnosis),
        ("Discharged On",   discharge_date),
    ]
    html = _wrap(
        accent=BRAND_GREEN, icon="✅",
        headline=f"Discharge Confirmation — {patient_name}",
        rows=rows,
        note="You have been successfully discharged. Please follow your prescribed medications and attend any scheduled follow-up appointments. Get well soon!",
    )
    send_email_async(to_email, f"[MediCare] You have been discharged — {patient_name}", html)


# ─────────────────────────────────────────────────────────────
# 3. Critical Vitals Alert
# ─────────────────────────────────────────────────────────────

def email_critical_vitals(
    to_email: str,
    doctor_name: str,
    patient_name: str,
    patient_id: str,
    ward: str,
    bed: Optional[str],
    bp: str,
    hr: int,
    spo2: int,
    temp: float,
    rr: Optional[int],
    sugar: Optional[float],
    nurse_name: str,
    nurse_notes: Optional[str],
) -> None:
    rows = [
        ("Patient",         f"{patient_name} ({patient_id})"),
        ("Ward / Bed",      f"{ward} / {bed or '—'}"),
        ("Blood Pressure",  bp),
        ("Heart Rate",      f"{hr} bpm"),
        ("SpO₂",            f"{spo2}%"),
        ("Temperature",     f"{temp} °C"),
    ]
    if rr:
        rows.append(("Respiratory Rate", f"{rr} /min"))
    if sugar:
        rows.append(("Blood Sugar", f"{sugar} mg/dL"))
    rows.append(("Recorded By", nurse_name))
    rows.append(("Time",        datetime.now().strftime("%d %b %Y, %I:%M %p")))

    note = "⚠️ CRITICAL VALUES DETECTED — Immediate attention required."
    if nurse_notes:
        note += f"\n\nNurse Notes:\n{nurse_notes}"

    html = _wrap(
        accent=BRAND_RED, icon="⚠️",
        headline=f"CRITICAL VITALS — {patient_name}",
        rows=rows,
        note=note,
    )
    send_email_async(to_email, f"[MediCare] ⚠️ CRITICAL VITALS — {patient_name}", html)


# ─────────────────────────────────────────────────────────────
# 4. Normal Vitals (alert_doctor=True but not critical)
# ─────────────────────────────────────────────────────────────

def email_vitals_recorded(
    to_email: str,
    doctor_name: str,
    patient_name: str,
    patient_id: str,
    bp: str,
    hr: int,
    spo2: int,
    temp: float,
    nurse_name: str,
) -> None:
    rows = [
        ("Patient",        f"{patient_name} ({patient_id})"),
        ("Blood Pressure", bp),
        ("Heart Rate",     f"{hr} bpm"),
        ("SpO₂",           f"{spo2}%"),
        ("Temperature",    f"{temp} °C"),
        ("Recorded By",    nurse_name),
        ("Time",           datetime.now().strftime("%d %b %Y, %I:%M %p")),
    ]
    html = _wrap(
        accent=BRAND_TEAL, icon="📊",
        headline=f"Vitals Update — {patient_name}",
        rows=rows,
    )
    send_email_async(to_email, f"[MediCare] Vitals Update — {patient_name}", html)


# ─────────────────────────────────────────────────────────────
# 5. New Diagnosis
# ─────────────────────────────────────────────────────────────

def email_new_diagnosis(
    to_email: str,            # nurse's email
    nurse_name: str,
    patient_name: str,
    patient_id: str,
    diagnosis: str,
    severity: str,
    treatment_plan: Optional[str],
    labs_ordered: Optional[str],
    doctor_name: str,
) -> None:
    rows = [
        ("Patient",   f"{patient_name} ({patient_id})"),
        ("Diagnosis", diagnosis),
        ("Severity",  severity.capitalize()),
        ("Doctor",    doctor_name),
        ("Date",      datetime.now().strftime("%d %b %Y, %I:%M %p")),
    ]
    note_parts = []
    if treatment_plan:
        note_parts.append(f"Treatment Plan:\n{treatment_plan}")
    if labs_ordered:
        note_parts.append(f"Labs Ordered:\n{labs_ordered}")
    html = _wrap(
        accent=BRAND_TEAL, icon="🩺",
        headline=f"New Diagnosis — {patient_name}",
        rows=rows,
        note="\n\n".join(note_parts) if note_parts else "",
    )
    send_email_async(to_email, f"[MediCare] New Diagnosis — {patient_name}", html)


# ─────────────────────────────────────────────────────────────
# 6. New Prescription
# ─────────────────────────────────────────────────────────────

def email_new_prescription(
    to_email: str,          # nurse's email
    nurse_name: str,
    patient_name: str,
    patient_id: str,
    medicine: str,
    dosage: str,
    route: str,
    frequency: str,
    duration: str,
    doctor_name: str,
    doctor_note: Optional[str],
) -> None:
    rows = [
        ("Patient",   f"{patient_name} ({patient_id})"),
        ("Medicine",  f"{medicine} {dosage}"),
        ("Route",     route),
        ("Frequency", frequency),
        ("Duration",  duration),
        ("Doctor",    doctor_name),
    ]
    html = _wrap(
        accent=BRAND_TEAL, icon="💊",
        headline=f"New Prescription — {patient_name}",
        rows=rows,
        note=f"Doctor's Note:\n{doctor_note}" if doctor_note else "",
    )
    send_email_async(to_email, f"[MediCare] New Rx: {medicine} — {patient_name}", html)


# ─────────────────────────────────────────────────────────────
# 7. Medication Administered
# ─────────────────────────────────────────────────────────────

def email_medication_administered(
    to_email: str,           # doctor's email
    doctor_name: str,
    patient_name: str,
    patient_id: str,
    ward: str,
    bed: Optional[str],
    medicine: str,
    dosage: str,
    route: str,
    given_at: str,
    nurse_name: str,
    nurse_note: Optional[str],
) -> None:
    rows = [
        ("Patient",         f"{patient_name} ({patient_id})"),
        ("Ward / Bed",      f"{ward} / {bed or '—'}"),
        ("Medicine",        f"{medicine} {dosage}"),
        ("Route",           route),
        ("Administered At", given_at),
        ("Administered By", nurse_name),
    ]
    html = _wrap(
        accent=BRAND_GREEN, icon="✅",
        headline=f"Medication Administered — {patient_name}",
        rows=rows,
        note=f"Nurse Observations:\n{nurse_note}" if nurse_note else "",
    )
    send_email_async(to_email, f"[MediCare] Med Given: {medicine} — {patient_name}", html)


# ─────────────────────────────────────────────────────────────
# 8. Nurse Medication Update to Doctor
# ─────────────────────────────────────────────────────────────

def email_nurse_update(
    to_email: str,          # doctor's email
    doctor_name: str,
    patient_name: str,
    patient_id: str,
    medicine: str,
    update_type: str,
    message: str,
    nurse_name: str,
) -> None:
    rows = [
        ("Patient",     f"{patient_name} ({patient_id})"),
        ("Medicine",    medicine),
        ("Update Type", update_type),
        ("Reported By", nurse_name),
        ("Time",        datetime.now().strftime("%d %b %Y, %I:%M %p")),
    ]
    html = _wrap(
        accent=BRAND_ORANGE, icon="📋",
        headline=f"Nurse Update: {update_type} — {patient_name}",
        rows=rows,
        note=f"Nurse Message:\n{message}",
    )
    send_email_async(to_email, f"[MediCare] Nurse Update: {update_type} — {patient_name}", html)


# ─────────────────────────────────────────────────────────────
# 9. Patient Transfer
# ─────────────────────────────────────────────────────────────

def email_patient_transferred(
    to_email: str,
    recipient_name: str,
    patient_name: str,
    patient_id: str,
    from_location: str,
    to_location: str,
    reason: str,
    notes: Optional[str],
) -> None:
    rows = [
        ("Patient",    f"{patient_name} ({patient_id})"),
        ("From",       from_location),
        ("To",         to_location),
        ("Reason",     reason),
        ("Date/Time",  datetime.now().strftime("%d %b %Y, %I:%M %p")),
    ]
    html = _wrap(
        accent=BRAND_BLUE, icon="🔄",
        headline=f"Patient Transferred — {patient_name}",
        rows=rows,
        note=f"Notes:\n{notes}" if notes else "",
    )
    send_email_async(to_email, f"[MediCare] Transfer: {patient_name} → {to_location}", html)


# ─────────────────────────────────────────────────────────────
# 10. Bill Settled
# ─────────────────────────────────────────────────────────────

def email_bill_settled(
    to_email: str,
    patient_name: str,
    patient_id: str,
    total_amount: float,
    insurance_covered: float,
    net_amount: float,
    pay_method: str,
) -> None:
    rows = [
        ("Patient",            f"{patient_name} ({patient_id})"),
        ("Total Charges",      f"₹{total_amount:,.2f}"),
        ("Insurance Covered",  f"₹{insurance_covered:,.2f}"),
        ("Amount Paid",        f"₹{net_amount:,.2f}"),
        ("Payment Method",     pay_method.capitalize()),
        ("Settled On",         datetime.now().strftime("%d %b %Y, %I:%M %p")),
    ]
    html = _wrap(
        accent=BRAND_GREEN, icon="🧾",
        headline=f"Bill Settled — {patient_name}",
        rows=rows,
        note="Thank you for choosing MediCare Hub. Your bill has been fully settled. Please keep this for your records.",
    )
    send_email_async(to_email, f"[MediCare] Bill Settled — ₹{net_amount:,.0f}", html)


# ─────────────────────────────────────────────────────────────
# 11. Bed Assigned (waiting list → bed)
# ─────────────────────────────────────────────────────────────

def email_bed_assigned(
    to_email: str,
    nurse_name: str,
    patient_name: str,
    patient_id: str,
    bed_num: str,
    ward: str,
) -> None:
    rows = [
        ("Patient",  f"{patient_name} ({patient_id})"),
        ("Bed",      bed_num),
        ("Ward",     ward),
        ("Time",     datetime.now().strftime("%d %b %Y, %I:%M %p")),
    ]
    html = _wrap(
        accent=BRAND_BLUE, icon="🛏️",
        headline=f"Bed Assigned — {patient_name}",
        rows=rows,
        note="Patient has been moved from the waiting list and assigned a bed. Please prepare the ward.",
    )
    send_email_async(to_email, f"[MediCare] Bed Assigned: {patient_name} → {bed_num}", html)


# ─────────────────────────────────────────────────────────────
# 12. Admin Broadcast
# ─────────────────────────────────────────────────────────────

def email_broadcast(
    to_email: str,
    recipient_name: str,
    title: str,
    body: str,
    priority: str,
) -> None:
    priority_icon = {"Urgent": "🚨", "High": "🔔", "Normal": "📢"}.get(priority, "📢")
    accent = {"Urgent": BRAND_RED, "High": BRAND_ORANGE, "Normal": BRAND_BLUE}.get(priority, BRAND_BLUE)
    rows = [
        ("Priority", priority),
        ("Sent On",  datetime.now().strftime("%d %b %Y, %I:%M %p")),
    ]
    html = _wrap(
        accent=accent, icon=priority_icon,
        headline=title,
        rows=rows,
        note=body,
    )
    send_email_async(to_email, f"[MediCare] {title}", html)