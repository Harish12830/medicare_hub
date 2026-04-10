from fastapi import FastAPI, HTTPException, Request, Form
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from starlette.middleware.sessions import SessionMiddleware
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from typing import Optional
import mysql.connector
import random
from datetime import datetime
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import os
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="MediCare Hub", version="2.0")
app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SESSION_SECRET_KEY", "change-me-in-production"),
)
templates = Jinja2Templates(directory="templates")

# ── DB Config ─────────────────────────────────────────────────────────────────
DB_CONFIG = {
    "host":     os.getenv("DB_HOST"),
    "user":     os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
    "database": os.getenv("DB_NAME"),
}

EMAIL_CONFIG = {
    "smtp_host":   os.getenv("EMAIL_SMTP_HOST"),
    "smtp_port":   int(os.getenv("EMAIL_SMTP_PORT")),
    "sender":      os.getenv("EMAIL_SENDER"),
    "password":    os.getenv("EMAIL_PASSWORD"),
    "sender_name": os.getenv("EMAIL_SENDER_NAME"),
}

ALL_SLOTS = [
    "09:00 AM", "10:00 AM", "11:00 AM", "12:00 PM",
    "01:00 PM", "02:00 PM", "03:00 PM", "04:00 PM", "05:00 PM"
]


def get_db():
    return mysql.connector.connect(**DB_CONFIG)


# ── Pydantic Models ───────────────────────────────────────────────────────────
class BookingRequest(BaseModel):
    doctor: str
    date: str
    time: str
    patient_name: str = "Guest"
    patient_email: Optional[str] = None
    appointment_type: str = "Normal"

class StatusUpdate(BaseModel):
    id: str
    status: str

class EmergencyOverride(BaseModel):
    doctor: str
    date: str
    time: str
    patient_name: str
    patient_email: Optional[str] = None
    override_message: str = "Your appointment has been overridden due to a medical emergency. Please rebook at your earliest convenience."


# ── Email Helper ──────────────────────────────────────────────────────────────
def send_email(to_email: str, subject: str, html_body: str) -> bool:
    if not to_email:
        return False
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"]    = f"{EMAIL_CONFIG['sender_name']} <{EMAIL_CONFIG['sender']}>"
        msg["To"]      = to_email
        msg.attach(MIMEText(html_body, "html"))
        with smtplib.SMTP(EMAIL_CONFIG["smtp_host"], EMAIL_CONFIG["smtp_port"]) as srv:
            srv.starttls()
            srv.login(EMAIL_CONFIG["sender"], EMAIL_CONFIG["password"])
            srv.sendmail(EMAIL_CONFIG["sender"], to_email, msg.as_string())
        return True
    except Exception as e:
        print(f"[Email Error] {e}")
        return False


def build_override_email(
    patient_name: str, doctor_name: str,
    original_date: str, original_time: str,
    booking_id: str,
    new_time: Optional[str], new_booking_id: Optional[str],
    override_message: str
) -> str:
    if new_time and new_booking_id:
        reschedule_block = f"""
        <div style="background:#f0fdf4;border:1px solid #86efac;border-left:4px solid #22c55e;
                    border-radius:10px;padding:18px 20px;margin:20px 0;">
            <p style="margin:0 0 8px 0;font-weight:700;color:#166534;font-size:15px;">
                ✅ You've been auto-rescheduled!
            </p>
            <table style="font-size:13px;color:#166534;border-collapse:collapse;">
                <tr>
                    <td style="padding:4px 12px 4px 0;font-weight:600;">New Time Slot:</td>
                    <td><strong>{new_time}</strong> — same date ({original_date})</td>
                </tr>
                <tr>
                    <td style="padding:4px 12px 4px 0;font-weight:600;">New Booking ID:</td>
                    <td style="font-family:monospace;font-weight:700;color:#15803d;">{new_booking_id}</td>
                </tr>
            </table>
            <p style="margin:10px 0 0 0;font-size:12px;color:#166534;">
                Please save your new Booking ID. If this time doesn't work, visit MediCare Hub to rebook.
            </p>
        </div>"""
    else:
        reschedule_block = """
        <div style="background:#fefce8;border:1px solid #fde047;border-left:4px solid #f59e0b;
                    border-radius:10px;padding:18px 20px;margin:20px 0;">
            <p style="margin:0;font-size:13px;color:#713f12;">
                ⚠️ No other slots are available on this date. Please visit MediCare Hub to choose a new date.
            </p>
        </div>"""

    return f"""<!DOCTYPE html>
<html><head><meta charset="UTF-8"></head>
<body style="margin:0;padding:0;background:#f0f4fa;font-family:'Segoe UI',Arial,sans-serif;">
<table width="100%" cellpadding="0" cellspacing="0" style="background:#f0f4fa;padding:32px 0;">
<tr><td align="center">
<table width="600" cellpadding="0" cellspacing="0"
       style="background:#fff;border-radius:16px;overflow:hidden;box-shadow:0 4px 24px rgba(11,30,61,0.1);">
  <tr><td style="background:#0b1e3d;padding:28px 36px;">
    <table width="100%"><tr>
      <td><span style="display:inline-block;background:#00b4a6;border-radius:10px;width:38px;height:38px;
                       text-align:center;line-height:38px;font-size:20px;vertical-align:middle;">🏥</span>
          <span style="font-size:18px;font-weight:700;color:white;vertical-align:middle;margin-left:10px;">MediCare Hub</span>
      </td>
      <td align="right"><span style="background:rgba(239,68,68,0.15);border:1px solid rgba(239,68,68,0.3);
                                     color:#fca5a5;font-size:11px;font-weight:700;padding:4px 12px;border-radius:20px;">
        🚨 EMERGENCY NOTICE</span></td>
    </tr></table>
  </td></tr>
  <tr><td style="padding:32px 36px;">
    <h2 style="margin:0 0 6px 0;font-size:22px;color:#0b1e3d;">Appointment Update, {patient_name}</h2>
    <p style="color:#5b7099;font-size:14px;margin:0 0 24px 0;">An important notice about your upcoming appointment.</p>

    <div style="background:#fef2f2;border:1px solid #fecaca;border-left:4px solid #ef4444;
                border-radius:10px;padding:18px 20px;margin-bottom:20px;">
      <p style="margin:0 0 8px 0;font-weight:700;color:#991b1b;font-size:15px;">⚠️ Your appointment has been overridden</p>
      <p style="margin:0;font-size:13px;color:#7f1d1d;line-height:1.6;">{override_message}</p>
    </div>

    <div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:18px 20px;margin-bottom:20px;">
      <p style="margin:0 0 12px 0;font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;color:#5b7099;">
        Original Appointment</p>
      <table style="font-size:13px;color:#0b1e3d;border-collapse:collapse;width:100%;">
        <tr><td style="padding:5px 16px 5px 0;font-weight:600;color:#5b7099;width:130px;">Booking ID</td>
            <td style="font-family:monospace;font-weight:700;color:#00b4a6;">{booking_id}</td></tr>
        <tr><td style="padding:5px 16px 5px 0;font-weight:600;color:#5b7099;">Doctor</td><td>{doctor_name}</td></tr>
        <tr><td style="padding:5px 16px 5px 0;font-weight:600;color:#5b7099;">Date</td><td>{original_date}</td></tr>
        <tr><td style="padding:5px 16px 5px 0;font-weight:600;color:#5b7099;">Original Time</td>
            <td><s style="color:#ef4444;">{original_time}</s> ❌ Overridden</td></tr>
      </table>
    </div>
    {reschedule_block}
    <p style="font-size:13px;color:#5b7099;line-height:1.7;margin-top:20px;">
      We sincerely apologise for the inconvenience. Emergency overrides are rare and only used in critical situations.
      Thank you for your understanding.
    </p>
  </td></tr>
  <tr><td style="background:#f8fafc;border-top:1px solid #e2e8f0;padding:20px 36px;text-align:center;">
    <p style="margin:0;font-size:12px;color:#5b7099;">MediCare Hub · Appointment Management System<br>
    <span style="color:#00b4a6;">support@medicarehub.com</span></p>
  </td></tr>
</table>
</td></tr>
</table>
</body></html>"""


def build_confirmation_email(
    patient_name: str, doctor_name: str,
    date: str, time: str, booking_id: str
) -> str:
    return f"""<!DOCTYPE html>
<html><head><meta charset="UTF-8"></head>
<body style="margin:0;padding:0;background:#f0f4fa;font-family:'Segoe UI',Arial,sans-serif;">
<table width="100%" cellpadding="0" cellspacing="0" style="background:#f0f4fa;padding:32px 0;">
<tr><td align="center">
<table width="600" cellpadding="0" cellspacing="0"
       style="background:#fff;border-radius:16px;overflow:hidden;box-shadow:0 4px 24px rgba(11,30,61,0.1);">
  <tr><td style="background:#0b1e3d;padding:28px 36px;">
    <table width="100%"><tr>
      <td><span style="display:inline-block;background:#00b4a6;border-radius:10px;width:38px;height:38px;
                       text-align:center;line-height:38px;font-size:20px;vertical-align:middle;">🏥</span>
          <span style="font-size:18px;font-weight:700;color:white;vertical-align:middle;margin-left:10px;">MediCare Hub</span>
      </td>
      <td align="right"><span style="background:rgba(239,68,68,0.15);border:1px solid rgba(239,68,68,0.3);
                                     color:#fca5a5;font-size:11px;font-weight:700;padding:4px 12px;border-radius:20px;">
        🚨 EMERGENCY BOOKING</span></td>
    </tr></table>
  </td></tr>
  <tr><td style="padding:32px 36px;">
    <h2 style="margin:0 0 6px 0;font-size:22px;color:#0b1e3d;">Emergency Appointment Confirmed</h2>
    <p style="color:#5b7099;font-size:14px;margin:0 0 24px 0;">Your emergency appointment has been booked, {patient_name}.</p>
    <div style="background:#f0fdf4;border:1px solid #86efac;border-left:4px solid #22c55e;
                border-radius:10px;padding:18px 20px;margin-bottom:20px;">
      <p style="margin:0 0 12px 0;font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;color:#166534;">
        Appointment Details</p>
      <table style="font-size:13px;color:#0b1e3d;border-collapse:collapse;width:100%;">
        <tr><td style="padding:5px 16px 5px 0;font-weight:600;color:#5b7099;width:130px;">Booking ID</td>
            <td style="font-family:monospace;font-weight:700;color:#22c55e;">{booking_id}</td></tr>
        <tr><td style="padding:5px 16px 5px 0;font-weight:600;color:#5b7099;">Doctor</td><td>{doctor_name}</td></tr>
        <tr><td style="padding:5px 16px 5px 0;font-weight:600;color:#5b7099;">Date</td><td>{date}</td></tr>
        <tr><td style="padding:5px 16px 5px 0;font-weight:600;color:#5b7099;">Time</td><td><strong>{time}</strong></td></tr>
        <tr><td style="padding:5px 16px 5px 0;font-weight:600;color:#5b7099;">Status</td>
            <td><span style="background:rgba(34,197,94,0.1);color:#166534;padding:2px 10px;border-radius:20px;font-weight:700;font-size:11px;">APPROVED</span></td></tr>
      </table>
    </div>
    <p style="font-size:13px;color:#5b7099;line-height:1.7;">
      Please arrive 10 minutes before your scheduled time. Keep your Booking ID handy for check-in.
    </p>
  </td></tr>
  <tr><td style="background:#f8fafc;border-top:1px solid #e2e8f0;padding:20px 36px;text-align:center;">
    <p style="margin:0;font-size:12px;color:#5b7099;">MediCare Hub · Appointment Management System<br>
    <span style="color:#00b4a6;">support@medicarehub.com</span></p>
  </td></tr>
</table>
</td></tr>
</table>
</body></html>"""


# ── Slot Helper ───────────────────────────────────────────────────────────────
def get_next_free_slot(cursor, doctor: str, date: str, after_time: str) -> Optional[str]:
    cursor.execute(
        """SELECT appointment_time FROM appointments
           WHERE doctor_name=%s AND appointment_date=%s
           AND status NOT IN ('Cancelled','Rejected','Emergency_Override')""",
        (doctor, date)
    )
    occupied = {r["appointment_time"] for r in cursor.fetchall()}
    try:
        start_idx = ALL_SLOTS.index(after_time) + 1
    except ValueError:
        start_idx = 0
    for slot in ALL_SLOTS[start_idx:]:
        if slot not in occupied:
            return slot
    return None


# ── Routes: Pages ─────────────────────────────────────────────────────────────
@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    if not request.session.get("user_id"):
        return RedirectResponse(url="/login", status_code=302)
    if request.session.get("role") == "doctor":
        return RedirectResponse(url="/doctor_dashboard", status_code=302)
    if request.session.get("role") == "admin":
        return RedirectResponse(url="/admin", status_code=302)
    return templates.TemplateResponse("patient.html", {
        "request":       request,
        "patient_email": request.session.get("user_email", ""),
        "patient_name":  request.session.get("user_name", "Guest"),
    })

@app.get("/doctor", response_class=HTMLResponse)
async def doctor_page(request: Request):
    if not request.session.get("user_id"):
        return RedirectResponse(url="/login", status_code=302)
    return templates.TemplateResponse("doctor.html", {
        "request":       request,
        "patient_email": request.session.get("user_email", ""),
    })

@app.get("/admin", response_class=HTMLResponse)
async def admin_page(request: Request):
    if request.session.get("role") != "admin":
        return RedirectResponse(url="/login", status_code=302)
    return templates.TemplateResponse("admin.html", {"request": request})


# ── API: Booked Slots ─────────────────────────────────────────────────────────
@app.get("/api/booked_slots")
async def booked_slots(doctor: str, date: str):
    if not doctor or not date:
        raise HTTPException(status_code=400, detail="Missing doctor or date")
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        """SELECT appointment_time FROM appointments
           WHERE doctor_name=%s AND appointment_date=%s
           AND status NOT IN ('Cancelled','Rejected')""",
        (doctor, date)
    )
    rows = cursor.fetchall()
    cursor.close(); conn.close()
    return {"booked": [r["appointment_time"] for r in rows]}


# ── API: Book Appointment ─────────────────────────────────────────────────────
@app.post("/api/book")
async def book_appointment(request: Request, data: BookingRequest):
    if not all([data.doctor, data.date, data.time]):
        raise HTTPException(status_code=400, detail="Missing fields")
    # Always source patient email from the authenticated session — never from client input
    patient_email = request.session.get("user_email") or None
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        """SELECT id FROM appointments
           WHERE doctor_name=%s AND appointment_date=%s AND appointment_time=%s
           AND status NOT IN ('Cancelled','Rejected','Emergency_Override')""",
        (data.doctor, data.date, data.time)
    )
    if cursor.fetchone():
        cursor.close(); conn.close()
        raise HTTPException(status_code=409, detail="Slot already booked.")
    booking_id = f"MCH-{datetime.now().year}-{random.randint(1000, 9999)}"
    cursor.execute(
        """INSERT INTO appointments
           (id, patient_name, patient_email, doctor_name, appointment_date,
            appointment_time, status, appointment_type)
           VALUES (%s,%s,%s,%s,%s,%s,'Pending',%s)""",
        (booking_id, data.patient_name, patient_email,
         data.doctor, data.date, data.time, data.appointment_type)
    )
    conn.commit()
    cursor.close(); conn.close()
    return {"booking_id": booking_id, "status": "success"}


# ── API: All Appointments ─────────────────────────────────────────────────────
@app.get("/api/appointments")
async def get_appointments():
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT id, patient_name, patient_email, doctor_name,
               DATE_FORMAT(appointment_date,'%Y-%m-%d') AS appointment_date,
               appointment_time, status, appointment_type,
               override_message, rescheduled_time, created_at
        FROM appointments ORDER BY appointment_date DESC, appointment_time ASC
    """)
    rows = cursor.fetchall()
    cursor.close(); conn.close()
    for r in rows:
        if r.get("created_at"):
            r["created_at"] = str(r["created_at"])
    return rows


# ── API: Doctors ─────────────────────────────────────────────────────────────
@app.get("/api/doctors")
async def get_doctors():
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT id, name, specialization, sub_title, avatar FROM doctors ORDER BY specialization, name")
    rows = cursor.fetchall()
    cursor.close(); conn.close()
    return rows


# ── API: My Appointments ──────────────────────────────────────────────────────
@app.get("/api/my_appointments")
async def my_appointments(patient: str = "Guest"):
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        """SELECT id, patient_name, doctor_name,
                  DATE_FORMAT(appointment_date,'%Y-%m-%d') AS appointment_date,
                  appointment_time, status, appointment_type,
                  override_message, rescheduled_time
           FROM appointments WHERE patient_name=%s
           ORDER BY appointment_date DESC""",
        (patient,)
    )
    rows = cursor.fetchall()
    cursor.close(); conn.close()
    return rows


# ── API: Update Status ────────────────────────────────────────────────────────
@app.post("/api/update_status")
async def update_status(data: StatusUpdate):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE appointments SET status=%s WHERE id=%s", (data.status, data.id))
    conn.commit()
    cursor.close(); conn.close()
    return {"status": "updated"}


# ── API: Emergency Override ───────────────────────────────────────────────────
@app.post("/api/emergency_override")
async def emergency_override(data: EmergencyOverride):
    """
    Flow:
      1. Find existing booking at the requested slot.
      2. Mark it Emergency_Override; find + book next free slot for that patient.
      3. Create the emergency booking (Approved).
      4. Email displaced patient: override notice + new slot details.
      5. Email emergency patient: booking confirmation.
    """
    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    # Find existing
    cursor.execute(
        """SELECT id, patient_name, patient_email, appointment_time
           FROM appointments
           WHERE doctor_name=%s AND appointment_date=%s AND appointment_time=%s
           AND status NOT IN ('Cancelled','Rejected','Emergency_Override')""",
        (data.doctor, data.date, data.time)
    )
    existing = cursor.fetchone()

    overridden_patient  = None
    overridden_id       = None
    overridden_email    = None
    new_reschedule_id   = None
    new_reschedule_time = None

    if existing:
        overridden_patient = existing["patient_name"]
        overridden_id      = existing["id"]
        overridden_email   = existing["patient_email"]

        # Find next free slot for displaced patient
        new_reschedule_time = get_next_free_slot(cursor, data.doctor, data.date, data.time)

        # Mark original as overridden
        cursor.execute(
            """UPDATE appointments
               SET status='Emergency_Override', override_message=%s, rescheduled_time=%s
               WHERE id=%s""",
            (data.override_message, new_reschedule_time, existing["id"])
        )

        # Auto-book the next free slot for displaced patient
        if new_reschedule_time:
            new_reschedule_id = f"MCH-{datetime.now().year}-{random.randint(1000, 9999)}"
            cursor.execute(
                """INSERT INTO appointments
                   (id, patient_name, patient_email, doctor_name, appointment_date,
                    appointment_time, status, appointment_type)
                   VALUES (%s,%s,%s,%s,%s,%s,'Approved','Normal')""",
                (new_reschedule_id, overridden_patient, overridden_email,
                 data.doctor, data.date, new_reschedule_time)
            )

    # Create emergency booking
    emergency_id = f"EMG-{datetime.now().year}-{random.randint(1000, 9999)}"
    cursor.execute(
        """INSERT INTO appointments
           (id, patient_name, patient_email, doctor_name, appointment_date,
            appointment_time, status, appointment_type)
           VALUES (%s,%s,%s,%s,%s,%s,'Approved','Emergency')""",
        (emergency_id, data.patient_name, data.patient_email,
         data.doctor, data.date, data.time)
    )
    conn.commit()
    cursor.close(); conn.close()

    # ── Emails ────────────────────────────────────────────────────────────────
    email_results = {}

    if overridden_email:
        html = build_override_email(
            patient_name     = overridden_patient,
            doctor_name      = data.doctor,
            original_date    = data.date,
            original_time    = data.time,
            booking_id       = overridden_id,
            new_time         = new_reschedule_time,
            new_booking_id   = new_reschedule_id,
            override_message = data.override_message
        )
        email_results["displaced_email"] = send_email(
            overridden_email,
            "⚠️ Your Appointment Has Been Rescheduled — MediCare Hub",
            html
        )

    if data.patient_email:
        html = build_confirmation_email(
            patient_name = data.patient_name,
            doctor_name  = data.doctor,
            date         = data.date,
            time         = data.time,
            booking_id   = emergency_id
        )
        email_results["emergency_email"] = send_email(
            data.patient_email,
            "🚨 Emergency Appointment Confirmed — MediCare Hub",
            html
        )

    return {
        "emergency_booking_id":   emergency_id,
        "overridden_appointment": overridden_id,
        "overridden_patient":     overridden_patient,
        "rescheduled_to":         new_reschedule_time,
        "reschedule_booking_id":  new_reschedule_id,
        "email_results":          email_results,
        "status": "success"
    }


# ── API: Delete Appointment ───────────────────────────────────────────────────
@app.delete("/api/appointments/{appointment_id}")
async def delete_appointment(appointment_id: str):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM appointments WHERE id=%s", (appointment_id,))
    if not cursor.fetchone():
        cursor.close(); conn.close()
        raise HTTPException(status_code=404, detail="Appointment not found")
    cursor.execute("DELETE FROM appointments WHERE id=%s", (appointment_id,))
    conn.commit()
    cursor.close(); conn.close()
    return {"status": "deleted", "id": appointment_id}


# ── API: Analytics ────────────────────────────────────────────────────────────
@app.get("/api/analytics")
async def analytics():
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT COUNT(*) AS total FROM appointments")
    total = cursor.fetchone()["total"]
    cursor.execute("SELECT status, COUNT(*) AS count FROM appointments GROUP BY status")
    by_status = {r["status"]: r["count"] for r in cursor.fetchall()}
    cursor.execute("SELECT doctor_name, COUNT(*) AS count FROM appointments GROUP BY doctor_name ORDER BY count DESC")
    by_doctor = cursor.fetchall()
    cursor.execute("""
        SELECT appointment_date, COUNT(*) AS count FROM appointments
        GROUP BY appointment_date ORDER BY appointment_date DESC LIMIT 7
    """)
    by_date = cursor.fetchall()
    for r in by_date: r["appointment_date"] = str(r["appointment_date"])
    cursor.close(); conn.close()
    return {"total": total, "by_status": by_status, "by_doctor": by_doctor, "by_date": by_date}



# ── Auth helper ───────────────────────────────────────────────────────────────
def get_user_by_email(email: str, password: str):
    """Return user row if credentials match, else None."""
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT id, name, email, password, role, doctor_name FROM users WHERE email=%s",
        (email,)
    )
    user = cursor.fetchone()
    cursor.close(); conn.close()
    if user and user["password"] == password:   # plain-text for now; use bcrypt in production
        return user
    return None


# ── Login / Logout ────────────────────────────────────────────────────────────
@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    if request.session.get("user_id"):
        return RedirectResponse(url=_home_for_role(request.session.get("role")), status_code=302)
    return templates.TemplateResponse("login.html", {"request": request})


@app.post("/login")
async def login_post(request: Request, email: str = Form(...), password: str = Form(...)):
    user = get_user_by_email(email.strip().lower(), password)
    if not user:
        return JSONResponse({"success": False, "message": "Invalid credentials"})
    request.session["user_id"]     = user["id"]
    request.session["user_name"]   = user["name"]
    request.session["user_email"]  = user["email"]
    request.session["role"]        = user["role"]
    request.session["doctor_name"] = user.get("doctor_name") or ""
    return JSONResponse({"success": True, "redirect": _home_for_role(user["role"])})


@app.post("/logout")
async def logout(request: Request):
    request.session.clear()
    return JSONResponse({"success": True})


@app.post("/register")
async def register_post(
    request: Request,
    name: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
):
    email = email.strip().lower()
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    # Check duplicate email
    cursor.execute("SELECT id FROM users WHERE email=%s", (email,))
    if cursor.fetchone():
        cursor.close(); conn.close()
        return JSONResponse({"success": False, "message": "An account with this email already exists."})
    cursor.execute(
        "INSERT INTO users (name, email, password, role) VALUES (%s, %s, %s, 'patient')",
        (name.strip(), email, password)
    )
    conn.commit()
    new_id = cursor.lastrowid
    cursor.close(); conn.close()
    # Auto-login after registration
    request.session["user_id"]     = new_id
    request.session["user_name"]   = name.strip()
    request.session["user_email"]  = email
    request.session["role"]        = "patient"
    request.session["doctor_name"] = ""
    return JSONResponse({"success": True, "redirect": "/"})


def _home_for_role(role: str) -> str:
    return {
        "doctor": "/doctor_dashboard",
        "admin":  "/admin",
    }.get(role, "/")


# ── Doctor Dashboard page ─────────────────────────────────────────────────────
@app.get("/doctor_dashboard", response_class=HTMLResponse)
async def doctor_dashboard(request: Request):
    if request.session.get("role") != "doctor":
        return RedirectResponse(url="/login", status_code=302)
    return templates.TemplateResponse("doctor_dashboard.html", {
        "request":     request,
        "doctor_name": request.session.get("doctor_name", ""),
    })


# ── API: Doctor schedule ──────────────────────────────────────────────────────
@app.get("/api/doctor_schedule")
async def doctor_schedule(doctor: str, date: str):
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        """SELECT id, patient_name, patient_email,
                  DATE_FORMAT(appointment_date,'%Y-%m-%d') AS appointment_date,
                  appointment_time, status, appointment_type,
                  override_message, rescheduled_time
           FROM appointments
           WHERE doctor_name=%s AND appointment_date=%s
           ORDER BY appointment_time ASC""",
        (doctor, date)
    )
    rows = cursor.fetchall()
    cursor.close(); conn.close()
    return rows
