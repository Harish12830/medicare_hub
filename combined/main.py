import os, logging
from fastapi import FastAPI, HTTPException, Depends, Request, File, UploadFile, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.exceptions import RequestValidationError
from sqlalchemy.orm import Session
from sqlalchemy import text, func, desc
from pydantic import BaseModel
from datetime import datetime, timezone, date as ddate

from database import MedSessionLocal, med_engine, AuthSessionLocal, auth_engine
import models, schemas, crud
import auth as auth_utils
import otp_service
import cert_service
import email_alerts
from scheduler import start_scheduler
from exceptions import (
    AuthenticationError, AccountPendingError, AccountSuspendedError,
    AccountRejectedError, DuplicateEmailError, InvalidRoleError
)

logging.basicConfig(level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")

# ── Create tables ──────────────────────────────────────────────────────────────
models.MedBase.metadata.create_all(bind=med_engine)
models.AuthBase.metadata.create_all(bind=auth_engine)

# ── Auto-migrate existing tables with new columns ─────────────────────────────
MED_COLS = [
    "ALTER TABLE medicines ADD COLUMN category    VARCHAR(100) NOT NULL DEFAULT 'General'",
    "ALTER TABLE medicines ADD COLUMN stock       INT NOT NULL DEFAULT 0",
    "ALTER TABLE medicines ADD COLUMN expiry_date DATE NULL DEFAULT NULL",
]
with med_engine.connect() as conn:
    for sql in MED_COLS:
        try: conn.execute(text(sql)); conn.commit()
        except: pass

AUTH_COLS = [
    "ALTER TABLE users ADD COLUMN admin_id         VARCHAR(50)  NULL UNIQUE",
    "ALTER TABLE users ADD COLUMN cert_doc_path    VARCHAR(512) NULL",
    "ALTER TABLE users ADD COLUMN cert_expiry_date DATE         NULL",
    "ALTER TABLE users ADD COLUMN cert_status      ENUM('valid','expiring_soon','expired','not_uploaded') NOT NULL DEFAULT 'not_uploaded'",
    "ALTER TABLE users ADD COLUMN email            VARCHAR(255) NULL",
]
with auth_engine.connect() as conn:
    for sql in AUTH_COLS:
        try: conn.execute(text(sql)); conn.commit()
        except: pass

# ── App ────────────────────────────────────────────────────────────────────────
app = FastAPI(title="MediCore")

@app.exception_handler(RequestValidationError)
async def validation_handler(request, exc):
    errors = exc.errors()
    first  = errors[0] if errors else {}
    field  = ' > '.join(str(x) for x in first.get('loc', [])[1:])
    msg    = first.get('msg', 'Validation error').replace('Value error, ', '')
    return JSONResponse(status_code=422,
        content={"detail": f"{field}: {msg}" if field else msg})

app.add_middleware(CORSMiddleware,
    allow_origins=["*"], allow_credentials=True,
    allow_methods=["GET","POST","PUT","PATCH","DELETE","OPTIONS"],
    allow_headers=["*"], max_age=600)

_scheduler = start_scheduler()

TEMPLATES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")

def html_file(name):
    path = os.path.join(TEMPLATES_DIR, name)
    if not os.path.exists(path):
        raise HTTPException(404, f"{name} not found in templates/")
    with open(path, "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())

def get_med_db():
    db = MedSessionLocal()
    try:    yield db
    finally: db.close()

def get_auth_db():
    db = AuthSessionLocal()
    try:    yield db
    finally: db.close()


# ══════════════════════════════════════════════════════════════════════════════
#  PAGES
# ══════════════════════════════════════════════════════════════════════════════
@app.get("/",        response_class=HTMLResponse)
def root():          return html_file("auth.html")

@app.get("/admin",   response_class=HTMLResponse)
def admin_page():    return html_file("admin.html")

@app.get("/doctor",  response_class=HTMLResponse)
def doctor_page():   return html_file("doctor.html")

@app.get("/patient", response_class=HTMLResponse)
def patient_page():  return html_file("patient.html")

@app.get("/pharm",   response_class=HTMLResponse)
def pharm_page():    return html_file("pharm.html")


# ══════════════════════════════════════════════════════════════════════════════
#  ADMIN LOGIN (email + password)
# ══════════════════════════════════════════════════════════════════════════════
@app.post("/auth/login", response_model=schemas.LoginResponse)
def admin_login(payload: schemas.StaffLogin, request: Request,
                db: Session = Depends(get_auth_db)):
    ip = request.client.host if request.client else "unknown"
    try:
        user  = auth_utils.login_user(db, payload.email, payload.password, ip)
        token = auth_utils.create_token(user.id, user.role, user.email or "")
        return schemas.LoginResponse(
            token=token,
            user=schemas.UserOut.model_validate(user),
            message=f"Welcome, {user.full_name}!")
    except AccountPendingError   as e: raise HTTPException(403, {"code":"PENDING",    "message":e.message})
    except AccountSuspendedError as e: raise HTTPException(403, {"code":"SUSPENDED",  "message":e.message})
    except AccountRejectedError  as e: raise HTTPException(403, {"code":"REJECTED",   "message":e.message})
    except AuthenticationError   as e: raise HTTPException(401, {"code":"AUTH_FAILED","message":e.message})


# ══════════════════════════════════════════════════════════════════════════════
#  OTP — STEP 1: REQUEST
# ══════════════════════════════════════════════════════════════════════════════
@app.post("/auth/otp/request", response_model=schemas.OTPResponse)
def request_otp(payload: schemas.OTPRequest, db: Session = Depends(get_auth_db)):
    role = payload.role.strip().lower()

    if role in ("doctor", "pharmacist"):
        if not payload.email:
            raise HTTPException(400, "Email is required for doctor/pharmacist login")

        user = db.query(models.User).filter(
            models.User.email == payload.email.strip().lower(),
            models.User.role  == role
        ).first()

        if not user:
            raise HTTPException(404,
                f"No {role} account found with email '{payload.email}'. "
                "Ask your admin to create your account first.")
        if user.status == "suspended":
            raise HTTPException(403, "Your account has been suspended")
        if user.status != "approved":
            raise HTTPException(403, "Your account is not active")

        code = otp_service.create_otp(db, user.id)
        _result = otp_service.send_otp_email(user.email, user.full_name, code, role)
        sent, err = (_result if isinstance(_result, tuple) else (_result, ""))

        if sent:
            return schemas.OTPResponse(
                success=True, message=f"OTP sent to {user.email}",
                method="email", name=user.full_name)
        else:
            return schemas.OTPResponse(
                success=True, message="Email failed. Use the OTP shown on screen.",
                method="screen", otp=code, name=user.full_name)

    elif role == "patient":
        # ── Accept Patient ID OR Email ────────────────────────────────────────
        if not payload.patient_id and not payload.email:
            raise HTTPException(400, "Patient ID or Email is required")

        user = None
        if payload.patient_id:
            pid  = payload.patient_id.strip().upper()
            user = db.query(models.User).filter(
                models.User.patient_id == pid,
                models.User.role       == "patient"
            ).first()
        if not user and payload.email:
            user = db.query(models.User).filter(
                models.User.email == payload.email.strip().lower(),
                models.User.role  == "patient"
            ).first()

        if not user:
            identifier = payload.patient_id or payload.email
            raise HTTPException(404,
                f"No patient found with '{identifier}'. Contact your admin.")
        if user.status == "suspended":
            raise HTTPException(403, "Your account has been suspended")

        code = otp_service.create_otp(db, user.id)

        # Send via email if patient has one
        if user.email:
            otp_service.send_otp_email(user.email, user.full_name, code, "patient")
            return schemas.OTPResponse(
                success=True, message=f"OTP sent to {user.email}",
                method="email", name=user.full_name)
        else:
            return schemas.OTPResponse(
                success=True, message="OTP generated. Enter the code shown on screen.",
                method="screen", otp=code, name=user.full_name)

    else:
        raise HTTPException(400, f"OTP login not supported for role: {role}")


# ══════════════════════════════════════════════════════════════════════════════
#  OTP — STEP 2: VERIFY
# ══════════════════════════════════════════════════════════════════════════════
@app.post("/auth/otp/verify", response_model=schemas.OTPResponse)
def verify_otp(payload: schemas.OTPVerify, db: Session = Depends(get_auth_db)):
    role = payload.role.strip().lower()

    if role in ("doctor", "pharmacist"):
        if not payload.email:
            raise HTTPException(400, "Email is required")
        user = db.query(models.User).filter(
            models.User.email == payload.email.strip().lower(),
            models.User.role  == role
        ).first()
    elif role == "patient":
        # ── Accept Patient ID OR Email ────────────────────────────────────────
        if not payload.patient_id and not payload.email:
            raise HTTPException(400, "Patient ID or Email is required")
        user = None
        if payload.patient_id:
            user = db.query(models.User).filter(
                models.User.patient_id == payload.patient_id.strip().upper(),
                models.User.role       == "patient"
            ).first()
        if not user and payload.email:
            user = db.query(models.User).filter(
                models.User.email == payload.email.strip().lower(),
                models.User.role  == "patient"
            ).first()
    else:
        raise HTTPException(400, f"Unsupported role: {role}")

    if not user:
        raise HTTPException(404, "User not found")

    if not otp_service.verify_otp(db, user.id, payload.otp_code.strip()):
        raise HTTPException(401,
            "Invalid or expired OTP. Please click 'Resend OTP' to get a new one.")

    user.last_login = datetime.now(timezone.utc)
    db.commit()

    identifier = user.email or user.patient_id or str(user.id)
    token = auth_utils.create_token(user.id, user.role, identifier)

    return schemas.OTPResponse(
        success=True, message=f"Welcome, {user.full_name}!",
        token=token, user=schemas.UserOut.model_validate(user))


# ══════════════════════════════════════════════════════════════════════════════
#  USER MANAGEMENT
# ══════════════════════════════════════════════════════════════════════════════
@app.post("/auth/create-staff", response_model=schemas.UserOut, status_code=201)
def create_staff(payload: schemas.CreateStaffUser, db: Session = Depends(get_auth_db)):
    try:
        return auth_utils.create_staff(
            db, payload.full_name, payload.email, payload.role, payload.phone or "")
    except DuplicateEmailError as e: raise HTTPException(409, e.message)
    except InvalidRoleError    as e: raise HTTPException(400, e.message)

@app.post("/auth/create-patient", response_model=schemas.UserOut, status_code=201)
def create_patient(payload: schemas.CreatePatient, db: Session = Depends(get_auth_db)):
    try:
        return auth_utils.create_patient(
            db, payload.full_name, payload.patient_id,
            payload.phone or "", payload.email or "")
    except DuplicateEmailError as e: raise HTTPException(409, e.message)

@app.get("/auth/users", response_model=list[schemas.UserOut])
def list_users(role: str = None, status: str = None, db: Session = Depends(get_auth_db)):
    q = db.query(models.User)
    if role:   q = q.filter(models.User.role   == role)
    if status: q = q.filter(models.User.status == status)
    return q.order_by(desc(models.User.created_at)).all()

@app.get("/auth/users/stats")
def user_stats(db: Session = Depends(get_auth_db)):
    by_status = {r[0]: r[1] for r in db.query(models.User.status, func.count(models.User.id)).group_by(models.User.status).all()}
    by_role   = {r[0]: r[1] for r in db.query(models.User.role,   func.count(models.User.id)).group_by(models.User.role).all()}
    return {"by_status": by_status, "by_role": by_role}

@app.get("/auth/users/{user_id}", response_model=schemas.UserOut)
def get_user(user_id: int, db: Session = Depends(get_auth_db)):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user: raise HTTPException(404, "User not found")
    return user

@app.post("/auth/approve/{user_id}", response_model=schemas.UserOut)
def approve_user(user_id: int, db: Session = Depends(get_auth_db)):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user: raise HTTPException(404, "User not found")
    user.status = "approved"; user.approved_at = datetime.now(timezone.utc)
    db.commit(); db.refresh(user); return user

@app.post("/auth/suspend/{user_id}", response_model=schemas.UserOut)
def suspend_user(user_id: int, db: Session = Depends(get_auth_db)):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user: raise HTTPException(404, "User not found")
    user.status = "suspended"; db.commit(); db.refresh(user); return user

@app.delete("/auth/users/{user_id}", status_code=204)
def delete_user(user_id: int, db: Session = Depends(get_auth_db)):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user: raise HTTPException(404, "User not found")
    db.delete(user); db.commit()

class ResetPasswordBody(BaseModel):
    new_password: str

@app.post("/auth/users/{user_id}/reset-password", response_model=schemas.UserOut)
def reset_password(user_id: int, body: ResetPasswordBody, db: Session = Depends(get_auth_db)):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user: raise HTTPException(404, "User not found")
    pw = body.new_password
    if len(pw) < 8:                      raise HTTPException(400, "Password must be at least 8 characters")
    if not any(c.isupper() for c in pw): raise HTTPException(400, "Must contain uppercase letter")
    if not any(c.isdigit() for c in pw): raise HTTPException(400, "Must contain a number")
    user.hashed_password = auth_utils.hash_password(pw)
    db.commit(); db.refresh(user); return user


# ══════════════════════════════════════════════════════════════════════════════
#  CERTIFICATE ROUTES
# ══════════════════════════════════════════════════════════════════════════════
@app.post("/auth/upload-cert/{user_id}", response_model=schemas.UserOut)
def upload_certificate(
    user_id     : int,
    expiry_date : str        = Form(...),
    file        : UploadFile = File(...),
    db          : Session    = Depends(get_auth_db),
):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user: raise HTTPException(404, "Doctor not found")
    if user.role not in ("doctor", "pharmacist"):
        raise HTTPException(400, "Certificates only for doctors and pharmacists")
    try:
        exp = ddate.fromisoformat(expiry_date)
    except ValueError:
        raise HTTPException(400, "Invalid date format. Use YYYY-MM-DD")
    if user.cert_doc_path and os.path.exists(user.cert_doc_path):
        os.remove(user.cert_doc_path)
    filepath = cert_service.save_certificate(file, user_id)
    user.cert_doc_path    = filepath
    user.cert_expiry_date = exp
    user.cert_status      = cert_service.compute_cert_status(exp)
    db.commit(); db.refresh(user)
    return user

@app.get("/auth/cert/{user_id}")
def get_certificate(user_id: int, db: Session = Depends(get_auth_db)):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user or not user.cert_doc_path:
        raise HTTPException(404, "Certificate not found")
    if not os.path.exists(user.cert_doc_path):
        raise HTTPException(404, "Certificate file missing from server")
    return FileResponse(user.cert_doc_path,
        filename=os.path.basename(user.cert_doc_path),
        media_type="application/octet-stream")

@app.delete("/auth/cert/{user_id}", status_code=204)
def delete_certificate(user_id: int, db: Session = Depends(get_auth_db)):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user: raise HTTPException(404, "Doctor not found")
    if user.cert_doc_path and os.path.exists(user.cert_doc_path):
        os.remove(user.cert_doc_path)
    user.cert_doc_path = None; user.cert_expiry_date = None
    user.cert_status   = "not_uploaded"
    db.commit()

@app.get("/auth/cert-summary")
def cert_summary(db: Session = Depends(get_auth_db)):
    return cert_service.get_cert_summary(db)

@app.post("/auth/cert-refresh")
def refresh_cert_statuses(db: Session = Depends(get_auth_db)):
    count = cert_service.refresh_all_cert_statuses(db)
    return {"updated": count, "message": f"{count} certificate statuses refreshed"}


# ══════════════════════════════════════════════════════════════════════════════
#  PRESCRIPTIONS
# ══════════════════════════════════════════════════════════════════════════════
@app.get("/prescriptions",  response_model=list[schemas.PrescriptionOut])
def get_prescriptions(db: Session = Depends(get_med_db)):
    return crud.get_prescriptions(db)

@app.post("/prescriptions", response_model=schemas.PrescriptionOut, status_code=201)
def create_prescription(p: schemas.PrescriptionCreate, db: Session = Depends(get_med_db)):
    return crud.create_prescription(db, p)

@app.delete("/prescriptions/{pid}", status_code=204)
def delete_prescription(pid: int, db: Session = Depends(get_med_db)):
    if not crud.delete_prescription(db, pid):
        raise HTTPException(404, "Prescription not found")


# ══════════════════════════════════════════════════════════════════════════════
#  MEDICINES
# ══════════════════════════════════════════════════════════════════════════════
@app.get("/medicines",      response_model=list[schemas.MedicineOut])
def get_medicines(db: Session = Depends(get_med_db)):
    return crud.get_medicines(db)

@app.post("/medicines",     response_model=schemas.MedicineOut, status_code=201)
def create_medicine(m: schemas.MedicineCreate, db: Session = Depends(get_med_db)):
    return crud.create_medicine(db, m)

@app.get("/expiry-alerts",  response_model=list[schemas.MedicineOut])
def expiry_alerts(days: int = 30, db: Session = Depends(get_med_db)):
    return crud.get_expiring_medicines(db, days)

@app.put("/medicines/{mid}",   response_model=schemas.MedicineOut)
@app.patch("/medicines/{mid}", response_model=schemas.MedicineOut)
def update_medicine(mid: int, m: schemas.MedicineUpdate, db: Session = Depends(get_med_db)):
    updated = crud.update_medicine(db, mid, m)
    if not updated: raise HTTPException(404, "Medicine not found")
    return updated

@app.delete("/medicines/{mid}", status_code=204)
def delete_medicine(mid: int, db: Session = Depends(get_med_db)):
    if not crud.delete_medicine(db, mid):
        raise HTTPException(404, "Medicine not found")

class DispenseBody(BaseModel):
    quantity: int

@app.post("/dispense/{mid}", response_model=schemas.MedicineOut)
def dispense(mid: int, body: DispenseBody, db: Session = Depends(get_med_db)):
    obj = db.query(models.Medicine).filter(models.Medicine.id == mid).first()
    if not obj: raise HTTPException(404, "Medicine not found")
    if obj.stock < body.quantity:
        raise HTTPException(400, f"Insufficient stock. Available: {obj.stock}")
    obj.stock -= body.quantity
    db.commit(); db.refresh(obj); return obj


# ══════════════════════════════════════════════════════════════════════════════
#  EMAIL ALERTS & SCHEDULER
# ══════════════════════════════════════════════════════════════════════════════
@app.post("/send-alerts")
def send_alerts(db: Session = Depends(get_med_db)):
    try:    return email_alerts.send_alert_email(db)
    except Exception as e: return {"sent": False, "error": str(e)}

@app.post("/trigger-alert-now")
def trigger_now(db: Session = Depends(get_med_db)):
    try:    return email_alerts.send_alert_email(db)
    except Exception as e: return {"sent": False, "error": str(e)}

@app.get("/scheduler-status")
def scheduler_status():
    return {"running": _scheduler.running, "jobs": [
        {"id": j.id, "name": j.name, "next_run": str(j.next_run_time)}
        for j in _scheduler.get_jobs()
    ]}


# ══════════════════════════════════════════════════════════════════════════════
#  FDA DRUG VALIDATION
# ══════════════════════════════════════════════════════════════════════════════
import requests as http_requests

@app.get("/validate-medicine")
def validate_medicine(name: str):
    if not name or len(name.strip()) < 2:
        return {"valid": False, "reason": "Name too short"}
    name = name.strip()
    for url in [
        f'https://api.fda.gov/drug/label.json?search=openfda.brand_name:"{name}"&limit=3',
        f'https://api.fda.gov/drug/label.json?search=openfda.generic_name:"{name}"&limit=3',
    ]:
        try:
            res = http_requests.get(url, timeout=8)
            if res.status_code == 200:
                data = res.json()
                if data.get("results"):
                    r       = data["results"][0]
                    brand   = r.get("openfda", {}).get("brand_name",   [None])[0]
                    generic = r.get("openfda", {}).get("generic_name", [None])[0]
                    return {"valid": True, "matched": brand or generic or name,
                            "brand": brand, "generic": generic}
        except Exception:
            continue
    return {"valid": False, "reason": f'"{name}" not found in FDA database'}


# ══════════════════════════════════════════════════════════════════════════════
#  GMAIL TEST ENDPOINT
# ══════════════════════════════════════════════════════════════════════════════
@app.get("/auth/test-email")
def test_email():
    import smtplib
    sender = otp_service.SENDER_EMAIL
    passw  = otp_service.SENDER_PASS.replace(" ", "")
    try:
        with smtplib.SMTP("smtp.gmail.com", 587, timeout=10) as s:
            s.ehlo(); s.starttls(); s.ehlo()
            s.login(sender, passw)
        return {"status": "✅ Gmail connected", "sender": sender,
                "message": "SMTP login successful. OTP emails will work."}
    except smtplib.SMTPAuthenticationError:
        return {"status": "❌ Auth failed", "sender": sender,
                "fix": "Go to https://myaccount.google.com/apppasswords → create new App Password"}
    except Exception as e:
        return {"status": f"❌ {type(e).__name__}", "error": str(e)}


# ══════════════════════════════════════════════════════════════════════════════
#  DEBUG
# ══════════════════════════════════════════════════════════════════════════════
@app.get("/debug/users")
def debug_users(db: Session = Depends(get_auth_db)):
    users = db.query(models.User).all()
    return [{"id": u.id, "full_name": u.full_name, "email": u.email,
             "patient_id": u.patient_id, "role": u.role, "status": u.status}
            for u in users]