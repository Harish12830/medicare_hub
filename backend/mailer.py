"""
mailer.py — MediCare Hub Email Notifications
=============================================
Email design matches the screenshot:
  • Blue gradient header with stethoscope icon
  • Large OTP-style display for codes / key values
  • Clean white card body
  • Security warning footer strip
  • Fully inline CSS — Gmail mobile safe
"""
from __future__ import annotations
import os, smtplib, threading, random, string
from datetime import datetime
from typing import Optional

SMTP_USER = os.getenv("SMTP_USER", "your_gmail@gmail.com")
SMTP_PASS = os.getenv("SMTP_PASS", "xxxx xxxx xxxx xxxx")
SMTP_FROM = os.getenv("SMTP_FROM", f"MediCare Hub <{SMTP_USER}>")
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))

BLUE    = "#1a56db"
BLUE_DK = "#1342b0"
BLUE_LT = "#e8f0fe"
RED     = "#dc2626"
RED_LT  = "#fee2e2"
GREEN   = "#15803d"
GREEN_LT= "#dcfce7"
AMBER   = "#b45309"
AMBER_LT= "#fef3c7"
TEAL    = "#0891b2"
TEAL_LT = "#e0f7fa"
NAVY    = "#0f172a"
TEXT    = "#0d1b2a"
MUTED   = "#5a7184"
BORDER  = "#e2e8f0"
SURFACE = "#f7f9fc"
BG      = "#f0f4f8"

SEV = {"critical":(RED,"🔴"),"moderate":(AMBER,"🟡"),"stable":(GREEN,"🟢")}
PRI = {"Urgent":(RED,"🚨"),"High":(AMBER,"🔔"),"Normal":(BLUE,"📢")}


# ── SMTP ──────────────────────────────────────────────────────

def _send(to:str, subject:str, html:str)->None:
    from email.mime.multipart import MIMEMultipart
    from email.mime.text import MIMEText
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"]=subject; msg["From"]=SMTP_FROM; msg["To"]=to
        msg.attach(MIMEText(subject.replace("[MediCare] ",""),"plain"))
        msg.attach(MIMEText(html,"html"))
        with smtplib.SMTP(SMTP_HOST,SMTP_PORT,timeout=15) as s:
            s.ehlo(); s.starttls(); s.ehlo()
            s.login(SMTP_USER,SMTP_PASS)
            s.sendmail(SMTP_USER,to,msg.as_string())
        print(f"[MAIL] ✓  {subject!r}  →  {to}")
    except Exception as e:
        print(f"[MAIL] ✗  {subject!r}  →  {to}  :  {e}")

def send(to:str,subject:str,html:str)->None:
    if not to or "@" not in to:
        print(f"[MAIL] skip — bad address: {to!r}"); return
    threading.Thread(target=_send,args=(to,subject,html),daemon=True).start()


# ── Helpers ───────────────────────────────────────────────────

def _now()->str: return datetime.now().strftime("%d %b %Y, %I:%M %p")

def inr(v:float)->str:
    """Indian currency format: ₹10,00,000"""
    if v==0: return "₹0"
    s=f"{int(v):,}"
    # convert Western commas to Indian grouping
    parts=s.split(",")
    if len(parts)>1:
        last=parts[-1]
        rest=",".join(parts[:-1])
        # re-group the rest in pairs
        rest=rest.replace(",","")
        groups=[]
        while len(rest)>2:
            groups.insert(0,rest[-2:]); rest=rest[:-2]
        if rest: groups.insert(0,rest)
        s=",".join(groups)+","+last if groups else last
    dec=f"{v:.2f}".split(".")[1]
    return f"₹{s}.{dec}"


# ── Base email shell (OTP-card design) ────────────────────────

def _shell(
    header_color: str,         # gradient start color
    header_sub:   str,         # small subtitle under brand name  e.g. "Doctor Portal"
    recipient:    str,         # first name for "Hello X 👋"
    subtitle:     str,         # line under hello  e.g. "Your one-time login code."
    body_html:    str,         # inner HTML between subtitle and warning
    warning:      str = "",    # bottom amber/red strip text
    icon:         str = "🩺",  # header icon (stethoscope by default)
) -> str:
    year = datetime.now().year
    warn_html = (
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0">'
        f'<tr><td style="background:{AMBER_LT};border:1px solid #fcd34d;'
        f'border-radius:8px;padding:12px 16px;font-size:12px;color:{AMBER};'
        f'font-family:Arial,sans-serif">⚠️ &nbsp;{warning}</td></tr></table>'
    ) if warning else ""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1.0"/>
<meta name="color-scheme" content="light"/>
<title>MediCare Hub</title>
</head>
<body style="margin:0;padding:0;background:{BG};-webkit-text-size-adjust:100%">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"
       style="background:{BG};padding:28px 12px">
<tr><td align="center">

  <!-- Card -->
  <table role="presentation" width="560" cellpadding="0" cellspacing="0"
         style="max-width:560px;width:100%;background:#ffffff;
                border-radius:16px;overflow:hidden;
                box-shadow:0 4px 24px rgba(0,0,0,0.12)">

    <!-- ── Blue gradient header ── -->
    <tr>
      <td style="background:linear-gradient(135deg,{header_color} 0%,{BLUE_DK} 100%);
                 padding:36px 32px;text-align:center">
        <!-- Stethoscope / icon -->
        <div style="font-size:48px;line-height:1;margin-bottom:14px">{icon}</div>
        <div style="color:#ffffff;font-size:22px;font-weight:700;
                    font-family:Arial,sans-serif;letter-spacing:-0.3px;
                    margin-bottom:6px">MediCare Hub</div>
        <div style="color:rgba(255,255,255,0.80);font-size:13px;
                    font-family:Arial,sans-serif">{header_sub}</div>
      </td>
    </tr>

    <!-- ── White body ── -->
    <tr>
      <td style="padding:28px 32px 24px">

        <!-- Hello greeting -->
        <p style="margin:0 0 6px;font-size:16px;font-weight:400;
                  color:{TEXT};font-family:Arial,sans-serif">
          Hello <strong>{recipient}</strong> 👋
        </p>
        <p style="margin:0 0 24px;font-size:14px;color:{MUTED};
                  font-family:Arial,sans-serif;line-height:1.6">
          {subtitle}
        </p>

        {body_html}

        <div style="height:20px"></div>
        {warn_html}

      </td>
    </tr>

    <!-- ── Footer ── -->
    <tr>
      <td style="padding:14px 32px 20px;border-top:1px solid {BORDER}">
        <p style="margin:0;font-size:11px;color:{MUTED};text-align:center;
                  font-family:Arial,sans-serif;line-height:1.7">
          This is an automated notification from
          <strong style="color:{TEXT}">MediCare Hub</strong>.<br/>
          Do not reply to this email.&nbsp;&nbsp;·&nbsp;&nbsp;&copy; {year} MediCare Hub
        </p>
      </td>
    </tr>

  </table>
  <!-- /Card -->

</td></tr>
</table>
</body>
</html>"""


# ── Reusable block builders ────────────────────────────────────

def _big_display(value: str, label: str, color: str = BLUE) -> str:
    """Large spaced OTP/code display box — like the 3 1 6 2 5 5 in screenshot."""
    chars = "  ".join(str(value))
    return (
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0">'
        f'<tr><td style="background:{BG};border:2px dashed {BORDER};'
        f'border-radius:12px;padding:28px 16px;text-align:center">'
        f'<div style="font-size:36px;font-weight:700;letter-spacing:8px;'
        f'color:{color};font-family:Arial,sans-serif;line-height:1">{chars}</div>'
        f'<div style="font-size:12px;color:{MUTED};font-family:Arial,sans-serif;'
        f'margin-top:10px">{label}</div>'
        f'</td></tr></table>'
    )


def _info_rows(rows: list[tuple[str,str]]) -> str:
    """Table of label→value rows."""
    cells = "".join(
        f'<tr>'
        f'<td style="padding:9px 0;font-size:13px;color:{MUTED};'
        f'font-family:Arial,sans-serif;border-bottom:1px solid {BORDER};'
        f'width:42%;vertical-align:top">{lbl}</td>'
        f'<td style="padding:9px 0 9px 12px;font-size:13px;color:{TEXT};'
        f'font-weight:600;font-family:Arial,sans-serif;'
        f'border-bottom:1px solid {BORDER};vertical-align:top">{val}</td>'
        f'</tr>'
        for lbl, val in rows
    )
    return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0"'
            f' style="margin-bottom:16px">{cells}</table>')


def _badge(text:str, bg:str, color:str)->str:
    return (f'<span style="display:inline-block;padding:2px 10px;border-radius:99px;'
            f'font-size:11px;font-weight:600;background:{bg};color:{color};'
            f'font-family:Arial,sans-serif">{text}</span>')

def _sev(s:str)->str:
    c,i=SEV.get(s.lower(),(MUTED,"•")); return _badge(f"{i} {s.capitalize()}",c+"22",c)

def _highlight_box(label:str, value:str, bg:str, color:str)->str:
    return (
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0"'
        f' style="margin-top:14px">'
        f'<tr><td style="background:{bg};border-radius:10px;padding:14px 18px">'
        f'<div style="font-size:11px;color:{color};font-family:Arial,sans-serif;'
        f'text-transform:uppercase;letter-spacing:.08em;margin-bottom:4px;font-weight:600">{label}</div>'
        f'<div style="font-size:22px;font-weight:700;color:{color};'
        f'font-family:Arial,sans-serif">{value}</div>'
        f'</td></tr></table>'
    )


# ═════════════════════════════════════════════════════════════
# 1. Patient Admitted
# ═════════════════════════════════════════════════════════════

def email_patient_admitted(
    to_email:str, patient_name:str, patient_id:str,
    diagnosis:str, severity:str, ward:str, bed:Optional[str],
    doctor_name:str, nurse_name:str, waiting:bool,
)->None:
    location=f"Waiting list for {ward}" if waiting else f"{ward} / {bed or '—'}"
    rows=[
        ("Patient ID",  f'<span style="font-family:monospace">{patient_id}</span>'),
        ("Diagnosis",   diagnosis),
        ("Severity",    _sev(severity)),
        ("Location",    location),
        ("Doctor",      doctor_name),
        ("Nurse",       nurse_name),
        ("Time",        _now()),
    ]
    note_text=("✅ Successfully admitted. Follow the assigned care plan."
               if not waiting else
               "⏳ No beds in requested ward. Patient placed on waiting list.")
    body=(
        _info_rows(rows)
        +f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>'
        f'<td style="background:{BLUE_LT};border-left:4px solid {BLUE};border-radius:6px;'
        f'padding:12px 14px;font-size:13px;color:{TEXT};font-family:Arial,sans-serif">'
        f'{note_text}</td></tr></table>'
    )
    html=_shell(BLUE,"Admission Notification",patient_name,
                "A new patient admission has been recorded in MediCare Hub.",
                body,"",icon="🏥")
    send(to_email,f"[MediCare] 🏥 Patient Admitted — {patient_name}",html)


# ═════════════════════════════════════════════════════════════
# 2. Patient Discharged
# ═════════════════════════════════════════════════════════════

def email_patient_discharged(
    to_email:str, patient_name:str, patient_id:str,
    diagnosis:str, discharge_date:str,
)->None:
    rows=[
        ("Patient ID",      f'<span style="font-family:monospace">{patient_id}</span>'),
        ("Final Diagnosis",  diagnosis),
        ("Discharged On",   discharge_date),
        ("Time",            _now()),
    ]
    body=(
        _info_rows(rows)
        +f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>'
        f'<td style="background:{GREEN_LT};border-left:4px solid {GREEN};border-radius:6px;'
        f'padding:12px 14px;font-size:13px;color:{TEXT};font-family:Arial,sans-serif">'
        f'Please follow your prescribed medications and attend any scheduled follow-up '
        f'appointments. Get well soon! 💙</td></tr></table>'
    )
    html=_shell(GREEN,"Discharge Confirmation",patient_name,
                "Your discharge from MediCare Hub has been confirmed.",
                body,"",icon="✅")
    send(to_email,f"[MediCare] ✅ Discharge Confirmed — {patient_name}",html)


# ═════════════════════════════════════════════════════════════
# 3. Critical Vitals Alert
# ═════════════════════════════════════════════════════════════

def email_critical_vitals(
    to_email:str, doctor_name:str, patient_name:str, patient_id:str,
    ward:str, bed:Optional[str],
    bp:str, hr:int, spo2:int, temp:float,
    rr:Optional[int], sugar:Optional[float],
    nurse_name:str, nurse_notes:Optional[str],
)->None:
    def flag(v,bad): return f'<strong style="color:{RED}">⚠️ {v}</strong>' if bad else str(v)
    rows=[
        ("Patient",       f"<strong>{patient_name}</strong> ({patient_id})"),
        ("Ward / Bed",    f"{ward} / {bed or '—'}"),
        ("Blood Pressure",bp),
        ("Heart Rate",    flag(f"{hr} bpm",hr>120 or hr<50)),
        ("SpO₂",          flag(f"{spo2}%",spo2<94)),
        ("Temperature",   flag(f"{temp} °C",temp>38.5)),
    ]
    if rr:    rows.append(("Resp. Rate",f"{rr} /min"))
    if sugar: rows.append(("Blood Sugar",f"{sugar} mg/dL"))
    rows+=[("Recorded By",nurse_name),("Time",_now())]
    note="Immediate clinical attention required."
    if nurse_notes: note+=f" Nurse Notes: {nurse_notes}"
    body=(
        _info_rows(rows)
        +f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>'
        f'<td style="background:{RED_LT};border-left:4px solid {RED};border-radius:6px;'
        f'padding:12px 14px;font-size:13px;color:{RED};font-family:Arial,sans-serif;font-weight:600">'
        f'🚨 CRITICAL VALUES DETECTED — {note}</td></tr></table>'
    )
    html=_shell(RED,"Critical Vitals Alert",doctor_name,
                f"Critical vitals recorded for patient {patient_name}.",
                body,
                "Never ignore a critical vitals alert. Please review immediately.",
                icon="⚠️")
    send(to_email,f"[MediCare] ⚠️ CRITICAL VITALS — {patient_name} (Urgent)",html)


# ═════════════════════════════════════════════════════════════
# 4. Normal Vitals Update
# ═════════════════════════════════════════════════════════════

def email_vitals_recorded(
    to_email:str, doctor_name:str, patient_name:str, patient_id:str,
    bp:str, hr:int, spo2:int, temp:float, nurse_name:str,
)->None:
    rows=[
        ("Patient",       f"<strong>{patient_name}</strong> ({patient_id})"),
        ("Blood Pressure",bp),
        ("Heart Rate",    f"{hr} bpm"),
        ("SpO₂",          f"{spo2}%"),
        ("Temperature",   f"{temp} °C"),
        ("Recorded By",   nurse_name),
        ("Time",          _now()),
    ]
    html=_shell(TEAL,"Vitals Update",doctor_name,
                f"Vitals have been recorded for {patient_name} by {nurse_name}.",
                _info_rows(rows),"",icon="📊")
    send(to_email,f"[MediCare] 📊 Vitals Update — {patient_name}",html)


# ═════════════════════════════════════════════════════════════
# 5. New Diagnosis
# ═════════════════════════════════════════════════════════════

def email_new_diagnosis(
    to_email:str, nurse_name:str, patient_name:str, patient_id:str,
    diagnosis:str, severity:str,
    treatment_plan:Optional[str], labs_ordered:Optional[str],
    doctor_name:str,
)->None:
    rows=[
        ("Patient",  f"<strong>{patient_name}</strong> ({patient_id})"),
        ("Diagnosis",diagnosis),
        ("Severity", _sev(severity)),
        ("Doctor",   doctor_name),
        ("Time",     _now()),
    ]
    extra=""
    if treatment_plan:
        extra+=(f'<p style="margin:12px 0 4px;font-size:12px;font-weight:700;color:{MUTED};'
                f'text-transform:uppercase;font-family:Arial,sans-serif">Treatment Plan</p>'
                f'<p style="margin:0;font-size:13px;color:{TEXT};font-family:Arial,sans-serif;'
                f'line-height:1.6">{treatment_plan}</p>')
    if labs_ordered:
        extra+=(f'<p style="margin:12px 0 4px;font-size:12px;font-weight:700;color:{MUTED};'
                f'text-transform:uppercase;font-family:Arial,sans-serif">Labs Ordered</p>'
                f'<p style="margin:0;font-size:13px;color:{TEXT};font-family:Arial,sans-serif;'
                f'line-height:1.6">{labs_ordered}</p>')
    html=_shell(TEAL,"New Diagnosis",nurse_name,
                f"New diagnosis orders from Dr. {doctor_name} for {patient_name}.",
                _info_rows(rows)+extra,"",icon="🩺")
    send(to_email,f"[MediCare] 🩺 New Diagnosis — {patient_name}",html)


# ═════════════════════════════════════════════════════════════
# 6. New Prescription
# ═════════════════════════════════════════════════════════════

def email_new_prescription(
    to_email:str, nurse_name:str, patient_name:str, patient_id:str,
    medicine:str, dosage:str, route:str, frequency:str, duration:str,
    doctor_name:str, doctor_note:Optional[str],
)->None:
    rows=[
        ("Patient",   f"<strong>{patient_name}</strong> ({patient_id})"),
        ("Medicine",  _badge(f"{medicine} {dosage}",BLUE_LT,BLUE)),
        ("Route",     route),
        ("Frequency", frequency),
        ("Duration",  duration),
        ("Doctor",    doctor_name),
        ("Time",      _now()),
    ]
    note_html=""
    if doctor_note:
        note_html=(f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0">'
                   f'<tr><td style="background:{BLUE_LT};border-left:4px solid {BLUE};'
                   f'border-radius:6px;padding:12px 14px;font-size:13px;color:{TEXT};'
                   f'font-family:Arial,sans-serif"><strong>Doctor\'s Note:</strong><br/>{doctor_note}'
                   f'</td></tr></table>')
    html=_shell(TEAL,"New Prescription",nurse_name,
                f"A new prescription has been issued by Dr. {doctor_name} for {patient_name}.",
                _info_rows(rows)+note_html,"",icon="💊")
    send(to_email,f"[MediCare] 💊 New Rx: {medicine} — {patient_name}",html)


# ═════════════════════════════════════════════════════════════
# 7. Medication Administered
# ═════════════════════════════════════════════════════════════

def email_medication_administered(
    to_email:str, doctor_name:str, patient_name:str, patient_id:str,
    ward:str, bed:Optional[str], medicine:str, dosage:str, route:str,
    given_at:str, nurse_name:str, nurse_note:Optional[str],
)->None:
    rows=[
        ("Patient",        f"<strong>{patient_name}</strong> ({patient_id})"),
        ("Ward / Bed",     f"{ward} / {bed or '—'}"),
        ("Medicine",       _badge(f"{medicine} {dosage}",BLUE_LT,BLUE)),
        ("Route",          route),
        ("Administered At",given_at),
        ("Administered By",nurse_name),
    ]
    note_html=""
    if nurse_note:
        note_html=(f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0">'
                   f'<tr><td style="background:{GREEN_LT};border-left:4px solid {GREEN};'
                   f'border-radius:6px;padding:12px 14px;font-size:13px;color:{TEXT};'
                   f'font-family:Arial,sans-serif"><strong>Nurse Observations:</strong><br/>{nurse_note}'
                   f'</td></tr></table>')
    html=_shell(GREEN,"Medication Administered",doctor_name,
                f"{medicine} has been administered to {patient_name} by {nurse_name}.",
                _info_rows(rows)+note_html,"",icon="✅")
    send(to_email,f"[MediCare] ✅ Med Given: {medicine} — {patient_name}",html)


# ═════════════════════════════════════════════════════════════
# 8. Nurse Update to Doctor
# ═════════════════════════════════════════════════════════════

def email_nurse_update(
    to_email:str, doctor_name:str, patient_name:str, patient_id:str,
    medicine:str, update_type:str, message:str, nurse_name:str,
)->None:
    rows=[
        ("Patient",    f"<strong>{patient_name}</strong> ({patient_id})"),
        ("Medicine",   medicine),
        ("Update Type",_badge(update_type,AMBER_LT,AMBER)),
        ("From",       nurse_name),
        ("Time",       _now()),
    ]
    msg_html=(f'<p style="margin:14px 0 6px;font-size:12px;font-weight:700;color:{MUTED};'
              f'text-transform:uppercase;font-family:Arial,sans-serif">Message from {nurse_name}</p>'
              f'<p style="margin:0;font-size:13px;color:{TEXT};font-family:Arial,sans-serif;'
              f'line-height:1.6;background:{AMBER_LT};border-left:4px solid {AMBER};'
              f'border-radius:6px;padding:12px 14px">{message}</p>')
    html=_shell(AMBER,"Nurse Update",doctor_name,
                f"Nurse {nurse_name} has sent you an update regarding {patient_name}.",
                _info_rows(rows)+msg_html,"",icon="📋")
    send(to_email,f"[MediCare] 📋 Nurse Update: {update_type} — {patient_name}",html)


# ═════════════════════════════════════════════════════════════
# 9. Patient Transfer
# ═════════════════════════════════════════════════════════════

def email_patient_transferred(
    to_email:str, recipient_name:str, patient_name:str, patient_id:str,
    from_location:str, to_location:str, reason:str, notes:Optional[str],
)->None:
    rows=[
        ("Patient", f"<strong>{patient_name}</strong> ({patient_id})"),
        ("From",    from_location),
        ("To",      _badge(to_location,BLUE_LT,BLUE)),
        ("Reason",  reason),
        ("Time",    _now()),
    ]
    note_html=""
    if notes:
        note_html=(f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0">'
                   f'<tr><td style="background:{BLUE_LT};border-left:4px solid {BLUE};'
                   f'border-radius:6px;padding:12px 14px;font-size:13px;color:{TEXT};'
                   f'font-family:Arial,sans-serif"><strong>Notes:</strong><br/>{notes}'
                   f'</td></tr></table>')
    html=_shell(BLUE,"Patient Transfer",recipient_name,
                f"{patient_name} has been transferred from {from_location} to {to_location}.",
                _info_rows(rows)+note_html,"",icon="🔄")
    send(to_email,f"[MediCare] 🔄 Transfer: {patient_name} → {to_location}",html)


# ═════════════════════════════════════════════════════════════
# 10. Bill Settled  — uses highlight box for Net Payable
# ═════════════════════════════════════════════════════════════

def email_bill_settled(
    to_email:str, patient_name:str, patient_id:str,
    total_amount:float, insurance_covered:float,
    net_amount:float, pay_method:str,
)->None:
    rows=[
        ("Patient",          f"<strong>{patient_name}</strong> ({patient_id})"),
        ("Total Charges",    inr(total_amount)),
        ("Insurance Covered",_badge(inr(insurance_covered),GREEN_LT,GREEN) if insurance_covered else "None"),
        ("Payment Method",   pay_method.capitalize()),
        ("Settled On",       _now()),
    ]
    net_label=("₹0 — Fully Covered by Insurance"
               if net_amount<=0 else inr(net_amount))
    body=(
        _info_rows(rows)
        +_highlight_box("Net Amount Paid",net_label,GREEN_LT,GREEN)
    )
    html=_shell(GREEN,"Bill Settled",patient_name,
                "Your hospital bill has been fully settled. Thank you!",
                body,
                "Please retain this email as your payment confirmation.",
                icon="🧾")
    send(to_email,f"[MediCare] 🧾 Bill Settled — {inr(net_amount)}",html)


# ═════════════════════════════════════════════════════════════
# 11. Bed Assigned
# ═════════════════════════════════════════════════════════════

def email_bed_assigned(
    to_email:str, nurse_name:str, patient_name:str,
    patient_id:str, bed_num:str, ward:str,
)->None:
    rows=[
        ("Patient",f"<strong>{patient_name}</strong> ({patient_id})"),
        ("Bed",    _badge(bed_num,BLUE_LT,BLUE)),
        ("Ward",   ward),
        ("Time",   _now()),
    ]
    html=_shell(BLUE,"Bed Assigned",nurse_name,
                f"{patient_name} has been assigned a bed from the waiting list.",
                _info_rows(rows),"Please prepare the ward.",icon="🛏️")
    send(to_email,f"[MediCare] 🛏️ Bed Assigned: {patient_name} → {bed_num}",html)


# ═════════════════════════════════════════════════════════════
# 12. Admin Broadcast — uses big display box for important value
# ═════════════════════════════════════════════════════════════

def email_broadcast(
    to_email:str, recipient_name:str,
    title:str, body:str, priority:str,
)->None:
    color,icon=PRI.get(priority,(BLUE,"📢"))
    lt = {RED:RED_LT,AMBER:AMBER_LT,BLUE:BLUE_LT}.get(color,BLUE_LT)
    rows=[
        ("Priority",_badge(priority,lt,color)),
        ("Sent To", recipient_name),
        ("Time",    _now()),
    ]
    msg_html=(f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0">'
              f'<tr><td style="background:{lt};border-left:4px solid {color};'
              f'border-radius:6px;padding:14px 16px;font-size:14px;color:{TEXT};'
              f'font-family:Arial,sans-serif;line-height:1.65">{body}</td></tr></table>')
    html=_shell(color,"Hospital Notification",recipient_name,
                "You have received a notification from MediCare Hub Admin.",
                _info_rows(rows)+msg_html,
                "MediCare staff will never ask you to share personal data via email.",
                icon=icon)
    send(to_email,f"[MediCare] {icon} {title}",html)