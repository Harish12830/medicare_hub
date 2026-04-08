"""
MediCare Hub — FastAPI Backend  v6.3
======================================
Jinja2 template edition — front-end files live in /templates/

Directory layout:
    medicare_backend/
    ├── main.py              ← this file
    ├── models.py
    ├── schemas.py
    ├── database.py
    ├── auth.py
    ├── requirements.txt
    ├── templates/
    │   ├── login.html
    │   ├── admin.html
    │   ├── doctor.html
    │   ├── nurse.html
    │   └── patient.html
    ├── static/              ← CSS / JS / images
    └── medicare_hub.db

Install & Run:
    pip install fastapi uvicorn sqlalchemy jinja2 python-jose python-multipart
    uvicorn main:app --reload --port 8000

Pages:
    http://localhost:8000/         → login.html
    http://localhost:8000/login    → login.html
    http://localhost:8000/admin    → admin.html
    http://localhost:8000/doctor   → doctor.html
    http://localhost:8000/nurse    → nurse.html
    http://localhost:8000/patient  → patient.html
    http://localhost:8000/api/docs → Swagger UI

Full list of fixes in v6.3 over v6.2:
  1.  version string corrected (was still "6.1.0" in v6.2)
  2.  unused import `Any` removed
  3.  double _get_patient_or_404() call in get_bill() removed
  4.  POST /api/patients/admit registered BEFORE GET/POST /{patient_id}
      (was after — FastAPI matched "admit" as a patient_id → 404)
  5.  POST /api/beds/auto-assign/{patient_id} registered BEFORE
      /{bed_num}/assign and /{bed_num}/status
      (was after — "auto-assign" matched as a bed_num)
  6.  GET  /api/notifications/unread-count registered BEFORE /{notif_id}/read
  7.  POST /api/notifications/read-all    registered BEFORE /{notif_id}/read
  8.  POST /api/notifications/send        registered BEFORE /{notif_id}/read
      (all three were after — FastAPI tried to match them as notif_id)
  9.  rx.is_given = True now actually set in administer_medication
  10. db.flush() added after deleting old insurance claim before inserting
      a new one (avoids FK constraint violation)
  11. Templates directory existence checked at startup with a clear error
  12. Static directory created with exist_ok so startup never crashes
  13. BASE_DIR uses abspath(__file__) — safe when uvicorn is run from a
      different working directory
"""

from __future__ import annotations

import os
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, date
from typing import Dict, List, Optional, Tuple

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

import models as M
import schemas as S
from auth import get_current_user, make_token, require_role
from database import get_db, init_db

# ─────────────────────────────────────────────────────────────
# Activity-log colour constants
# ─────────────────────────────────────────────────────────────
CLR_INFO    = "#1a56db"
CLR_SUCCESS = "#15803d"
CLR_WARN    = "#b45309"
CLR_DANGER  = "#dc2626"
CLR_CYAN    = "#0891b2"
CLR_PURPLE  = "#6d28d9"

# ─────────────────────────────────────────────────────────────
# Directory paths
# ─────────────────────────────────────────────────────────────
BASE_DIR      = os.path.dirname(os.path.abspath(__file__))
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")
STATIC_DIR    = os.path.join(BASE_DIR, "static")

if not os.path.isdir(TEMPLATES_DIR):
    raise RuntimeError(
        f"Templates directory not found: {TEMPLATES_DIR}\n"
        "Create it and add login.html, admin.html, doctor.html, nurse.html, patient.html"
    )
os.makedirs(STATIC_DIR, exist_ok=True)


# ─────────────────────────────────────────────────────────────
# App lifespan
# ─────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="MediCare Hub API",
    description=(
        "Hospital Management System — full structured FastAPI backend.\n\n"
        "Modules: Auth · Staff · Patients · Beds · Billing · "
        "Diagnoses · Prescriptions · Vitals · Medications · "
        "Patient Transfers · Notifications · Dashboards"
    ),
    version="6.3.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],          # tighten to your domain in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Jinja2 templates ─────────────────────────────────────────
templates = Jinja2Templates(directory=TEMPLATES_DIR)

# ── Static assets (CSS, JS, images) ─────────────────────────
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


# ─────────────────────────────────────────────────────────────
# HTML page routes  (Jinja2 TemplateResponse)
# MUST be registered before the /api/* routes.
# ─────────────────────────────────────────────────────────────

@app.get("/", include_in_schema=False)
def serve_login(request: Request):
    return templates.TemplateResponse("login.html", {"request": request, "page": "login"})


@app.get("/login", include_in_schema=False)
def serve_login_alias(request: Request):
    return templates.TemplateResponse("login.html", {"request": request, "page": "login"})


@app.get("/admin", include_in_schema=False)
def serve_admin(request: Request):
    return templates.TemplateResponse("admin.html", {"request": request, "page": "admin"})


@app.get("/doctor", include_in_schema=False)
def serve_doctor(request: Request):
    return templates.TemplateResponse("doctor.html", {"request": request, "page": "doctor"})


@app.get("/nurse", include_in_schema=False)
def serve_nurse(request: Request):
    return templates.TemplateResponse("nurse.html", {"request": request, "page": "nurse"})


@app.get("/patient", include_in_schema=False)
def serve_patient(request: Request):
    return templates.TemplateResponse("patient.html", {"request": request, "page": "patient"})


# ─────────────────────────────────────────────────────────────
# Insurance provider lookup
# ─────────────────────────────────────────────────────────────
INS_NAMES: Dict[str, str] = {
    "star":   "Star Health",
    "lic":    "LIC Health Protection",
    "niva":   "Niva Bupa",
    "hdfc":   "HDFC ERGO",
    "united": "United India",
}


# ─────────────────────────────────────────────────────────────
# DB fetch helpers
# ─────────────────────────────────────────────────────────────

def _get_patient_or_404(pid: str, db: Session) -> M.Patient:
    p = db.get(M.Patient, pid)
    if not p:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Patient '{pid}' not found")
    return p


def _get_staff_or_404(sid: str, db: Session) -> M.Staff:
    s = db.get(M.Staff, sid)
    if not s:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Staff '{sid}' not found")
    return s


def _get_bed_or_404(num: str, db: Session) -> M.Bed:
    b = db.query(M.Bed).filter(M.Bed.num == num).first()
    if not b:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Bed '{num}' not found")
    return b


# ─────────────────────────────────────────────────────────────
# ID generators
# ─────────────────────────────────────────────────────────────

def _next_patient_id(db: Session) -> str:
    count = db.query(M.Patient).count()
    return f"P-{1000 + count + 1}"


def _next_staff_id(role: str, db: Session) -> str:
    prefix = {"Doctor": "DR", "Nurse": "NR"}.get(role, "ST")
    count = db.query(M.Staff).filter(M.Staff.id.startswith(prefix)).count()
    return f"{prefix}{100 + count + 1}"


# ─────────────────────────────────────────────────────────────
# Notification / activity helpers
# ─────────────────────────────────────────────────────────────

def _push_notification(
    db: Session,
    to_id: Optional[str],
    to_role: str,
    from_id: str,
    from_name: str,
    title: str,
    body: str,
    priority: str = "Normal",
    link_to: str = "",
    patient_id: Optional[str] = None,
) -> None:
    db.add(M.Notification(
        id=f"N{uuid.uuid4().hex[:10]}",
        to_id=to_id,
        to_role=to_role,
        from_id=from_id,
        from_name=from_name,
        title=title,
        body=body,
        priority=priority,
        is_read=False,
        link_to=link_to or "",
        patient_id=patient_id,
    ))


def _log(db: Session, text: str, color: str = CLR_INFO) -> None:
    db.add(M.ActivityLog(text=text, color=color))


def _is_vitals_critical(hr: int, spo2: int, temp: float) -> bool:
    return spo2 < 94 or temp > 38.5 or hr > 120 or hr < 50


# ─────────────────────────────────────────────────────────────
# ORM → Pydantic schema converters
# ─────────────────────────────────────────────────────────────

def _patient_to_schema(p: M.Patient) -> S.PatientResponse:
    return S.PatientResponse(
        id=p.id,
        first_name=p.first_name, last_name=p.last_name,
        age=p.age, gender=p.gender, blood_group=p.blood_group,
        email=p.email, phone=p.phone,
        emergency_name=p.emergency_name, emergency_phone=p.emergency_phone,
        primary_dx=p.primary_dx, severity=p.severity,
        status=p.status, room_type=p.room_type,
        ward=p.ward, bed_num=p.bed_num, waiting_bed=p.waiting_bed,
        admitted_on=p.admitted_on, discharged_on=p.discharged_on,
        doctor_id=p.doctor_id, nurse_id=p.nurse_id, notes=p.notes,
    )


def _dx_to_schema(d: M.Diagnosis) -> S.DiagnosisResponse:
    return S.DiagnosisResponse(
        id=d.id, patient_id=d.patient_id, doctor_id=d.doctor_id,
        diagnosis=d.diagnosis, severity=d.severity,
        clinical_notes=d.clinical_notes, treatment_plan=d.treatment_plan,
        labs_ordered=d.labs_ordered, follow_up_date=d.follow_up_date,
        created_at=d.created_at,
    )


def _rx_to_schema(r: M.Prescription) -> S.PrescriptionResponse:
    admin = None
    if r.administration:
        admin = S.MedAdminResponse(
            id=r.administration.id,
            given=r.administration.given,
            given_at=r.administration.given_at,
            nurse_note=r.administration.nurse_note,
        )
    return S.PrescriptionResponse(
        id=r.id, patient_id=r.patient_id, doctor_id=r.doctor_id,
        medicine=r.medicine, dosage=r.dosage, route=r.route,
        frequency=r.frequency, duration=r.duration,
        doctor_note=r.doctor_note, prescribed_at=r.prescribed_at,
        is_given=r.is_given, administration=admin,
    )


def _vitals_to_schema(v: M.Vitals) -> S.VitalsResponse:
    return S.VitalsResponse(
        id=v.id, patient_id=v.patient_id, nurse_id=v.nurse_id,
        blood_pressure=v.blood_pressure, heart_rate=v.heart_rate,
        spo2=v.spo2, temperature=v.temperature,
        respiratory_rate=v.respiratory_rate, blood_sugar=v.blood_sugar,
        notes=v.notes, is_critical=v.is_critical, recorded_at=v.recorded_at,
    )


def _notif_to_schema(n: M.Notification) -> S.NotificationResponse:
    return S.NotificationResponse(
        id=n.id, to_id=n.to_id, to_role=n.to_role,
        from_id=n.from_id, from_name=n.from_name,
        title=n.title, body=n.body, priority=n.priority,
        is_read=n.is_read, link_to=n.link_to, created_at=n.created_at,
    )


def _bill_to_schema(b: M.Bill) -> S.BillResponse:
    ins = None
    if b.insurance_claim:
        c = b.insurance_claim
        ins = S.InsuranceClaimResponse(
            provider=c.provider, provider_name=c.provider_name,
            policy_number=c.policy_number, holder_name=c.holder_name,
            coverage_amount=c.coverage_amount, coverage_pct=c.coverage_pct,
            notes=c.notes, status=c.status,
            submitted_at=c.submitted_at, approved_at=c.approved_at,
        )
    return S.BillResponse(
        id=b.id, patient_id=b.patient_id, status=b.status,
        pay_method=b.pay_method, total_amount=b.total_amount,
        insurance_covered=b.insurance_covered, net_amount=b.net_amount,
        items=[S.BillItemSchema(name=i.name, amount=i.amount) for i in b.items],
        insurance_claim=ins, generated_at=b.generated_at, settled_at=b.settled_at,
    )


# ═════════════════════════════════════════════════════════════
# API STATUS
# ═════════════════════════════════════════════════════════════

@app.get("/api", tags=["Root"])
def api_root():
    return {
        "app": "MediCare Hub API",
        "version": "6.3.0",
        "docs": "/api/docs",
        "redoc": "/api/redoc",
        "status": "running",
        "modules": [
            "Auth", "Staff", "Patients", "Beds", "Billing",
            "Diagnoses", "Prescriptions", "Vitals",
            "Medications", "Transfers", "Notifications", "Dashboard",
        ],
    }


# ═════════════════════════════════════════════════════════════
# 1. AUTH
# ═════════════════════════════════════════════════════════════

@app.post(
    "/api/auth/login",
    response_model=S.LoginResponse,
    tags=["Auth"],
    summary="Login — returns a Bearer token",
)
def login(body: S.LoginRequest, db: Session = Depends(get_db)):
    """
    Role-based login. Returns a Bearer token for all subsequent requests.
      admin   → no extra fields
      doctor  → requires staff_id
      nurse   → requires staff_id
      patient → requires patient_id
    """
    role = body.role

    if role == "admin":
        return S.LoginResponse(
            token=make_token("admin", "ADM001"),
            role="admin", id="ADM001", name="Admin Ramesh", dept="Administration",
        )

    if role in ("doctor", "nurse"):
        if not body.staff_id:
            raise HTTPException(400, f"staff_id required for {role} login")
        role_label = "Doctor" if role == "doctor" else "Nurse"
        s = db.query(M.Staff).filter(
            M.Staff.id == body.staff_id,
            M.Staff.role == role_label,
        ).first()
        if not s:
            raise HTTPException(
                404,
                f"No {role_label} with id '{body.staff_id}'. "
                f"See /api/auth/doctors or /api/auth/nurses for valid IDs.",
            )
        return S.LoginResponse(
            token=make_token(role, s.id),
            role=role, id=s.id, name=s.name, dept=s.dept or "",
        )

    if role == "patient":
        if not body.patient_id:
            raise HTTPException(400, "patient_id required for patient login")
        p = _get_patient_or_404(body.patient_id, db)
        return S.LoginResponse(
            token=make_token("patient", p.id),
            role="patient", id=p.id, name=f"{p.first_name} {p.last_name}",
        )

    raise HTTPException(400, "role must be: admin | doctor | nurse | patient")


@app.get(
    "/api/auth/doctors",
    response_model=List[S.StaffLoginOption],
    tags=["Auth"],
    summary="List all doctors — for login picker and admit dropdown",
)
def list_doctors(db: Session = Depends(get_db)):
    return [
        S.StaffLoginOption(id=s.id, name=s.name, dept=s.dept or "", status=s.status)
        for s in db.query(M.Staff).filter(M.Staff.role == "Doctor").all()
    ]


@app.get(
    "/api/auth/nurses",
    response_model=List[S.StaffLoginOption],
    tags=["Auth"],
    summary="List all nurses — for login picker and admit dropdown",
)
def list_nurses(db: Session = Depends(get_db)):
    return [
        S.StaffLoginOption(id=s.id, name=s.name, dept=s.dept or "", status=s.status)
        for s in db.query(M.Staff).filter(M.Staff.role == "Nurse").all()
    ]


@app.get(
    "/api/auth/patients",
    response_model=List[S.PatientLoginOption],
    tags=["Auth"],
    summary="List all patients — for patient login picker",
)
def list_patients_for_login(db: Session = Depends(get_db)):
    return [
        S.PatientLoginOption(
            id=p.id,
            name=f"{p.first_name} {p.last_name}",
            status=p.status,
            dx=p.primary_dx,
        )
        for p in db.query(M.Patient).all()
    ]


# ═════════════════════════════════════════════════════════════
# 2. STAFF
# ═════════════════════════════════════════════════════════════

@app.get(
    "/api/staff",
    response_model=List[S.StaffResponse],
    tags=["Staff"],
    summary="List all staff (admin only)",
)
def get_all_staff(
    role: Optional[str] = Query(None, description="Filter by role: Doctor | Nurse"),
    user: Tuple = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    q = db.query(M.Staff)
    if role:
        q = q.filter(M.Staff.role == role)
    return [
        S.StaffResponse(
            id=s.id, name=s.name, role=s.role, dept=s.dept,
            email=s.email, ph=s.ph, status=s.status,
            username=s.username, created_at=s.created_at,
        )
        for s in q.all()
    ]


@app.get(
    "/api/staff/{staff_id}",
    response_model=S.StaffResponse,
    tags=["Staff"],
)
def get_staff_member(
    staff_id: str,
    user: Tuple = Depends(require_role("admin", "doctor", "nurse")),
    db: Session = Depends(get_db),
):
    s = _get_staff_or_404(staff_id, db)
    return S.StaffResponse(
        id=s.id, name=s.name, role=s.role, dept=s.dept,
        email=s.email, ph=s.ph, status=s.status,
        username=s.username, created_at=s.created_at,
    )


@app.post(
    "/api/staff",
    response_model=S.MessageResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Staff"],
    summary="Add new staff member",
)
def add_staff(
    body: S.StaffCreate,
    user: Tuple = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    is_clinical = body.role in ("Doctor", "Nurse")
    if is_clinical:
        if not body.username:
            raise HTTPException(400, "username is required for Doctor / Nurse")
        if not body.password:
            raise HTTPException(400, "password is required for Doctor / Nurse")
        if db.query(M.Staff).filter(M.Staff.username == body.username).first():
            raise HTTPException(409, f"Username '{body.username}' is already taken")

    new_id = _next_staff_id(body.role, db)
    db.add(M.Staff(
        id=new_id, name=body.name, role=body.role,
        dept=body.dept, email=body.email, ph=body.ph,
        status=body.status,
        username=body.username if is_clinical else None,
        password=body.password if is_clinical else None,
    ))
    _log(db, f"Staff added: {body.name} ({body.role}) — {new_id}", CLR_SUCCESS)
    db.commit()

    msg = f"{body.name} added. ID: {new_id}"
    if is_clinical:
        msg += f" | Login: {body.username} / {body.password}"
    return S.MessageResponse(message=msg)


@app.patch(
    "/api/staff/{staff_id}/status",
    response_model=S.MessageResponse,
    tags=["Staff"],
    summary="Toggle staff duty status",
)
def toggle_staff_status(
    staff_id: str,
    body: S.StaffStatusUpdate,
    user: Tuple = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    s = _get_staff_or_404(staff_id, db)
    s.status = body.status
    _log(db, f"{s.name} → {body.status}", CLR_CYAN)
    db.commit()
    return S.MessageResponse(message=f"{s.name} is now {body.status}")


@app.delete(
    "/api/staff/{staff_id}",
    response_model=S.MessageResponse,
    tags=["Staff"],
)
def remove_staff(
    staff_id: str,
    user: Tuple = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    s = _get_staff_or_404(staff_id, db)
    db.delete(s)
    _log(db, f"Staff removed: {s.name}", CLR_DANGER)
    db.commit()
    return S.MessageResponse(message=f"{s.name} removed")


# ═════════════════════════════════════════════════════════════
# 3. PATIENTS
#
# ROUTE ORDER IS CRITICAL — FastAPI matches top-to-bottom.
# Literal paths (/me, /admit) MUST come before /{patient_id}.
# ═════════════════════════════════════════════════════════════

@app.get(
    "/api/patients",
    response_model=List[S.PatientResponse],
    tags=["Patients"],
    summary="List patients with optional filters",
)
def list_patients(
    patient_status: Optional[str] = Query(None, alias="status"),
    sev: Optional[str]            = Query(None),
    doc: Optional[str]            = Query(None, description="Filter by doctor_id"),
    waiting: Optional[bool]       = Query(None),
    user: Tuple = Depends(require_role("admin", "doctor", "nurse")),
    db: Session = Depends(get_db),
):
    q = db.query(M.Patient)
    if patient_status:
        q = q.filter(M.Patient.status == patient_status)
    if sev:
        q = q.filter(M.Patient.severity == sev)
    if doc:
        q = q.filter(M.Patient.doctor_id == doc)
    if waiting is not None:
        q = q.filter(M.Patient.waiting_bed == waiting)
    return [_patient_to_schema(p) for p in q.all()]


# ── FIX #4: literal path — registered BEFORE /{patient_id} ──
@app.get(
    "/api/patients/me",
    response_model=S.PatientResponse,
    tags=["Patients"],
    summary="Patient portal — get own record from Bearer token",
)
def get_my_patient_record(
    user: Tuple = Depends(require_role("patient")),
    db: Session = Depends(get_db),
):
    _, uid = user
    return _patient_to_schema(_get_patient_or_404(uid, db))


# ── FIX #4: literal path — registered BEFORE /{patient_id} ──
@app.post(
    "/api/patients/admit",
    response_model=S.AdmitResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Patients"],
    summary="Admit a patient — auto waiting-list if no free beds",
)
def admit_patient(
    body: S.AdmitPatientRequest,
    user: Tuple = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    doc = db.query(M.Staff).filter(
        M.Staff.id == body.doctor_id, M.Staff.role == "Doctor"
    ).first()
    nur = db.query(M.Staff).filter(
        M.Staff.id == body.nurse_id, M.Staff.role == "Nurse"
    ).first()
    if not doc:
        raise HTTPException(404, f"Doctor '{body.doctor_id}' not found.")
    if not nur:
        raise HTTPException(404, f"Nurse '{body.nurse_id}' not found.")

    free_bed = db.query(M.Bed).filter(
        M.Bed.ward == body.room_type,
        M.Bed.status == "free",
    ).first()
    waiting = free_bed is None
    pid     = _next_patient_id(db)
    bed_num = free_bed.num if free_bed else None
    ward    = body.room_type if free_bed else "Waiting"
    if free_bed:
        free_bed.status = "occ"

    patient = M.Patient(
        id=pid,
        first_name=body.first_name, last_name=body.last_name,
        age=body.age, gender=body.gender, blood_group=body.blood_group,
        email=body.email, phone=body.phone,
        emergency_name=body.emergency_name, emergency_phone=body.emergency_phone,
        primary_dx=body.primary_dx, severity=body.severity,
        status="admitted",
        room_type=body.room_type, ward=ward, bed_num=bed_num,
        waiting_bed=waiting,
        admitted_on=date.today(),
        doctor_id=body.doctor_id, nurse_id=body.nurse_id,
        notes=body.notes or "Newly admitted.",
    )
    db.add(patient)
    _log(
        db,
        f"{body.first_name} {body.last_name} admitted"
        + (" — WAITING for " + body.room_type if waiting else f" → {ward}/{bed_num}"),
        CLR_INFO,
    )
    _push_notification(
        db, to_id=body.nurse_id, to_role="nurse",
        from_id="ADM001", from_name="Admin",
        title=f"New Patient: {body.first_name} {body.last_name}",
        body=(
            f"{body.first_name} {body.last_name} ({pid}) admitted. "
            + (f"On waiting list for {body.room_type}." if waiting else f"Ward: {ward}/{bed_num}.")
        ),
        priority="High", link_to="n-dash", patient_id=pid,
    )
    db.commit()
    db.refresh(patient)
    return S.AdmitResponse(
        message=(
            f"{body.first_name} {body.last_name} admitted"
            + (" — added to waiting list" if waiting else f" → {ward}/{bed_num}")
        ),
        patient=_patient_to_schema(patient),
        assigned_doctor=doc.name,
        assigned_nurse=nur.name,
        waiting=waiting,
    )


# ── Parameterised — AFTER all fixed /api/patients/... paths ──
@app.get(
    "/api/patients/{patient_id}",
    response_model=S.PatientResponse,
    tags=["Patients"],
)
def get_patient(
    patient_id: str,
    user: Tuple = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    role, uid = user
    p = _get_patient_or_404(patient_id, db)
    if role == "patient" and uid != patient_id:
        raise HTTPException(403, "Patients can only view their own record")
    return _patient_to_schema(p)


@app.post(
    "/api/patients/{patient_id}/discharge",
    response_model=S.DischargeResponse,
    tags=["Patients"],
    summary="Discharge patient — frees bed, notifies patient",
)
def discharge_patient(
    patient_id: str,
    user: Tuple = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    p = _get_patient_or_404(patient_id, db)
    if p.status == "discharged":
        raise HTTPException(400, "Patient is already discharged")

    p.status = "discharged"
    p.discharged_on = date.today()

    if p.bed_num:
        bed = db.query(M.Bed).filter(M.Bed.num == p.bed_num).first()
        if bed:
            bed.status = "free"

    last_dx = p.diagnoses[-1].diagnosis if p.diagnoses else p.primary_dx
    _log(db, f"{p.first_name} {p.last_name} discharged", CLR_SUCCESS)
    _push_notification(
        db, to_id=patient_id, to_role="patient",
        from_id="ADM001", from_name="Admin",
        title="Discharge Confirmation",
        body=(
            f"Dear {p.first_name}, you have been discharged on {p.discharged_on}. "
            f"Diagnosis: {last_dx}. Follow your prescribed medications."
        ),
        priority="High", link_to="p-records", patient_id=patient_id,
    )
    db.commit()
    db.refresh(p)
    return S.DischargeResponse(
        message=f"{p.first_name} {p.last_name} discharged",
        patient=_patient_to_schema(p),
    )


# ═════════════════════════════════════════════════════════════
# 4. PATIENT TRANSFERS
# ═════════════════════════════════════════════════════════════

@app.post(
    "/api/patients/{patient_id}/transfer",
    response_model=S.TransferResponse,
    tags=["Transfers"],
    summary="Transfer admitted patient to a different ward/bed",
)
def transfer_patient(
    patient_id: str,
    body: S.TransferRequest,
    user: Tuple = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    p = _get_patient_or_404(patient_id, db)
    if p.status == "discharged":
        raise HTTPException(400, "Cannot transfer a discharged patient")

    new_bed = _get_bed_or_404(body.new_bed, db)
    if new_bed.ward != body.new_ward:
        raise HTTPException(400, f"Bed '{body.new_bed}' is not in ward '{body.new_ward}'")
    if new_bed.status != "free":
        raise HTTPException(400, f"Bed '{body.new_bed}' is not free (status: {new_bed.status})")
    if body.new_bed == p.bed_num:
        raise HTTPException(400, "Patient is already in that bed")

    if p.bed_num:
        old_bed = db.query(M.Bed).filter(M.Bed.num == p.bed_num).first()
        if old_bed:
            old_bed.status = "free"

    old_ward    = p.ward    or "—"
    old_bed_num = p.bed_num or "—"

    transfer = M.PatientTransfer(
        id=f"TR{uuid.uuid4().hex[:10]}",
        patient_id=patient_id,
        from_ward=old_ward, from_bed=old_bed_num,
        to_ward=body.new_ward, to_bed=body.new_bed,
        reason=body.reason, notes=body.notes or "",
        authorised_by="Admin",
        transferred_at=datetime.utcnow(),
    )
    db.add(transfer)

    p.ward        = body.new_ward
    p.bed_num     = body.new_bed
    p.room_type   = body.new_ward
    p.waiting_bed = False
    new_bed.status = "occ"

    old_loc = f"{old_ward}/{old_bed_num}"
    new_loc = f"{body.new_ward}/{body.new_bed}"

    _log(db, f"{p.first_name} {p.last_name} transferred: {old_loc} → {new_loc}", CLR_CYAN)
    _push_notification(
        db, to_id=p.doctor_id, to_role="doctor",
        from_id="ADM001", from_name="Admin",
        title=f"Patient Transferred — {p.first_name} {p.last_name}",
        body=(
            f"{p.first_name} {p.last_name} ({p.id}) transferred.\n"
            f"From: {old_loc}\nTo: {new_loc}\nReason: {body.reason}"
            + (f"\nNotes: {body.notes}" if body.notes else "")
        ),
        priority="High", link_to="d-patients", patient_id=patient_id,
    )
    _push_notification(
        db, to_id=p.nurse_id, to_role="nurse",
        from_id="ADM001", from_name="Admin",
        title=f"Patient Transferred — {p.first_name} {p.last_name}",
        body=(
            f"{p.first_name} {p.last_name} moved to {body.new_bed} in {body.new_ward}.\n"
            f"Reason: {body.reason}" + (f"\nNotes: {body.notes}" if body.notes else "")
        ),
        priority="High", link_to="n-dash", patient_id=patient_id,
    )
    _push_notification(
        db, to_id=patient_id, to_role="patient",
        from_id="ADM001", from_name="Admin",
        title="Ward Transfer",
        body=(
            f"Dear {p.first_name}, you have been transferred from {old_loc} "
            f"to {body.new_ward} / {body.new_bed}. Reason: {body.reason}."
        ),
        priority="Normal", link_to="p-records", patient_id=patient_id,
    )
    db.commit()
    db.refresh(transfer)

    return S.TransferResponse(
        message=f"{p.first_name} {p.last_name} transferred: {old_loc} → {new_loc}",
        transfer_record=S.TransferRecord(
            id=transfer.id, patient_id=transfer.patient_id,
            from_ward=transfer.from_ward, from_bed=transfer.from_bed,
            to_ward=transfer.to_ward, to_bed=transfer.to_bed,
            reason=transfer.reason, notes=transfer.notes,
            authorised_by=transfer.authorised_by,
            transferred_at=transfer.transferred_at,
        ),
        patient=_patient_to_schema(p),
    )


@app.get(
    "/api/patients/{patient_id}/transfers",
    response_model=List[S.TransferRecord],
    tags=["Transfers"],
    summary="Transfer history for a patient",
)
def get_transfer_history(
    patient_id: str,
    user: Tuple = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    role, uid = user
    p = _get_patient_or_404(patient_id, db)
    if role == "patient" and uid != patient_id:
        raise HTTPException(403, "Access denied")
    return [
        S.TransferRecord(
            id=t.id, patient_id=t.patient_id,
            from_ward=t.from_ward, from_bed=t.from_bed,
            to_ward=t.to_ward, to_bed=t.to_bed,
            reason=t.reason, notes=t.notes,
            authorised_by=t.authorised_by, transferred_at=t.transferred_at,
        )
        for t in sorted(p.transfers, key=lambda x: x.transferred_at, reverse=True)
    ]


# ═════════════════════════════════════════════════════════════
# 5. BEDS
#
# ROUTE ORDER:
#   /api/beds/summary                  literal  — before /{bed_num}
#   /api/beds/auto-assign/{patient_id} literal prefix — before /{bed_num}/...
#   /api/beds                          collection
#   /api/beds/{bed_num}/status         parameterised sub-routes
#   /api/beds/{bed_num}/assign
# ═════════════════════════════════════════════════════════════

@app.get(
    "/api/beds/summary",
    response_model=List[S.BedWardSummary],
    tags=["Beds"],
    summary="Ward-level bed count summary",
)
def bed_summary(
    user: Tuple = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    beds: List[M.Bed] = db.query(M.Bed).all()
    wards: Dict[str, Dict] = {}
    for b in beds:
        w = b.ward
        if w not in wards:
            wards[w] = {"ward": w, "total": 0, "free": 0, "occ": 0, "maint": 0}
        wards[w]["total"] += 1
        wards[w][b.status] = wards[w].get(b.status, 0) + 1
    return [S.BedWardSummary(**v) for v in wards.values()]


# ── FIX #5: literal prefix — registered BEFORE /{bed_num}/... ─
@app.post(
    "/api/beds/auto-assign/{patient_id}",
    response_model=S.MessageResponse,
    tags=["Beds"],
    summary="Auto-assign first free bed matching patient's room type",
)
def auto_assign_bed(
    patient_id: str,
    user: Tuple = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    p = _get_patient_or_404(patient_id, db)
    if not p.waiting_bed:
        raise HTTPException(400, "Patient is not on the waiting list")
    free = db.query(M.Bed).filter(
        M.Bed.ward == p.room_type, M.Bed.status == "free"
    ).first()
    if not free:
        raise HTTPException(404, f"No free beds in {p.room_type}")
    p.bed_num     = free.num
    p.ward        = p.room_type
    p.waiting_bed = False
    free.status   = "occ"
    _log(db, f"{p.first_name} {p.last_name} auto-assigned to {free.num}", CLR_SUCCESS)
    _push_notification(
        db, to_id=p.nurse_id, to_role="nurse",
        from_id="ADM001", from_name="Admin",
        title=f"Bed Assigned — {p.first_name} {p.last_name}",
        body=f"Auto-assigned to {free.num} in {p.room_type}.",
        priority="High", link_to="n-dash", patient_id=p.id,
    )
    db.commit()
    return S.MessageResponse(message=f"{p.first_name} {p.last_name} auto-assigned to {free.num}")


@app.get(
    "/api/beds",
    response_model=List[S.BedResponse],
    tags=["Beds"],
)
def list_beds(
    ward: Optional[str] = Query(None),
    bed_status: Optional[str] = Query(None, alias="status"),
    user: Tuple = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    q = db.query(M.Bed)
    if ward:
        q = q.filter(M.Bed.ward == ward)
    if bed_status:
        q = q.filter(M.Bed.status == bed_status)
    return [S.BedResponse(id=b.id, ward=b.ward, num=b.num, status=b.status) for b in q.all()]


@app.post(
    "/api/beds",
    response_model=S.MessageResponse,
    status_code=201,
    tags=["Beds"],
)
def add_bed(
    body: S.BedCreate,
    user: Tuple = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    if db.query(M.Bed).filter(M.Bed.num == body.num).first():
        raise HTTPException(409, f"Bed '{body.num}' already exists")
    db.add(M.Bed(ward=body.ward, num=body.num, status=body.status))
    _log(db, f"Bed {body.num} added to {body.ward}", CLR_SUCCESS)
    db.commit()
    return S.MessageResponse(message=f"Bed {body.num} added to {body.ward}")


@app.patch(
    "/api/beds/{bed_num}/status",
    response_model=S.MessageResponse,
    tags=["Beds"],
)
def set_bed_status(
    bed_num: str,
    body: S.BedStatusUpdate,
    user: Tuple = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    bed = _get_bed_or_404(bed_num, db)
    occ_patient = db.query(M.Patient).filter(
        M.Patient.bed_num == bed_num,
        M.Patient.status  == "admitted",
    ).first()
    if bed.status == "occ" and occ_patient and body.status != "occ":
        raise HTTPException(
            400,
            f"Bed occupied by {occ_patient.first_name} {occ_patient.last_name}. Discharge first.",
        )
    bed.status = body.status
    _log(db, f"Bed {bed_num} → {body.status}", CLR_WARN)
    db.commit()
    return S.MessageResponse(message=f"Bed {bed_num} is now {body.status}")


@app.post(
    "/api/beds/{bed_num}/assign",
    response_model=S.MessageResponse,
    tags=["Beds"],
    summary="Assign a waiting-list patient to a specific free bed",
)
def assign_bed(
    bed_num: str,
    body: S.BedAssignRequest,
    user: Tuple = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    bed = _get_bed_or_404(bed_num, db)
    if bed.status != "free":
        raise HTTPException(400, f"Bed '{bed_num}' is not free")
    p = _get_patient_or_404(body.patient_id, db)
    if not p.waiting_bed:
        raise HTTPException(400, "Patient is not on the waiting list")

    p.bed_num     = bed_num
    p.ward        = bed.ward
    p.waiting_bed = False
    bed.status    = "occ"

    _log(db, f"{p.first_name} {p.last_name} assigned to {bed_num} from waiting list", CLR_SUCCESS)
    _push_notification(
        db, to_id=p.nurse_id, to_role="nurse",
        from_id="ADM001", from_name="Admin",
        title=f"Bed Assigned — {p.first_name} {p.last_name}",
        body=f"{p.first_name} {p.last_name} assigned to {bed_num} in {bed.ward}.",
        priority="High", link_to="n-dash", patient_id=p.id,
    )
    db.commit()
    return S.MessageResponse(message=f"{p.first_name} {p.last_name} assigned to {bed_num}")


# ═════════════════════════════════════════════════════════════
# 6. BILLING
#
# ROUTE ORDER:
#   /api/billing/settled/all      literal — BEFORE /{patient_id}
#   /api/billing/{patient_id}     parameterised
#   /api/billing/{patient_id}/... parameterised sub-routes
# ═════════════════════════════════════════════════════════════

@app.get(
    "/api/billing/settled/all",
    response_model=List[S.SettledBillSummary],
    tags=["Billing"],
    summary="All settled bills",
)
def settled_bills(
    user: Tuple = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    result = []
    for b in db.query(M.Bill).filter(M.Bill.status == "Settled").all():
        p    = db.get(M.Patient, b.patient_id)
        name = f"{p.first_name} {p.last_name}" if p else "—"
        result.append(S.SettledBillSummary(
            id=b.id, patient_id=b.patient_id, patient_name=name,
            total_amount=b.total_amount, insurance_covered=b.insurance_covered,
            net_amount=b.net_amount, pay_method=b.pay_method, settled_at=b.settled_at,
        ))
    return result


# ── FIX #3: only one _get_patient_or_404 call, not two ───────
@app.get(
    "/api/billing/{patient_id}",
    response_model=S.BillResponse,
    tags=["Billing"],
)
def get_bill(
    patient_id: str,
    user: Tuple = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    role, uid = user
    if role == "patient" and uid != patient_id:
        raise HTTPException(403, "Access denied")
    p = _get_patient_or_404(patient_id, db)
    if not p.bill:
        raise HTTPException(404, "No bill generated yet for this patient")
    return _bill_to_schema(p.bill)


@app.post(
    "/api/billing/{patient_id}/draft",
    response_model=S.BillResponse,
    tags=["Billing"],
    summary="Save charge items — bill stays Pending until settled",
)
def save_bill_draft(
    patient_id: str,
    body: S.BillDraftRequest,
    user: Tuple = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    p     = _get_patient_or_404(patient_id, db)
    total = sum(i.amount for i in body.items)

    if p.bill:
        for item in p.bill.items:
            db.delete(item)
        bill = p.bill
        bill.pay_method        = body.pay_method
        bill.total_amount      = total
        bill.net_amount        = total
        bill.insurance_covered = 0.0
        bill.status            = "Pending Payment"
    else:
        bill = M.Bill(
            id=f"BILL{uuid.uuid4().hex[:8]}",
            patient_id=patient_id,
            status="Pending Payment",
            pay_method=body.pay_method,
            total_amount=total,
            net_amount=total,
            insurance_covered=0.0,
        )
        db.add(bill)
        db.flush()   # materialise bill.id before adding items

    for item in body.items:
        db.add(M.BillItem(bill_id=bill.id, name=item.name, amount=item.amount))

    _log(db, f"Bill draft saved — {p.first_name} {p.last_name} ₹{total:,.0f}", CLR_PURPLE)
    db.commit()
    db.refresh(bill)
    return _bill_to_schema(bill)


@app.post(
    "/api/billing/{patient_id}/insurance",
    response_model=S.BillResponse,
    tags=["Billing"],
    summary="Submit insurance claim",
)
def submit_insurance(
    patient_id: str,
    body: S.InsuranceClaimRequest,
    user: Tuple = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    p = _get_patient_or_404(patient_id, db)
    if not p.bill:
        raise HTTPException(400, "Save a bill draft first via POST /api/billing/{id}/draft")

    # FIX #10: flush after delete so FK slot is free before insert
    if p.bill.insurance_claim:
        db.delete(p.bill.insurance_claim)
        db.flush()

    db.add(M.InsuranceClaim(
        bill_id=p.bill.id,
        provider=body.provider,
        provider_name=INS_NAMES.get(body.provider, body.provider),
        policy_number=body.policy_number,
        holder_name=body.holder_name or f"{p.first_name} {p.last_name}",
        coverage_amount=body.coverage_amount,
        coverage_pct=body.coverage_pct,
        notes=body.notes or "",
        status="Pending Verification",
    ))
    _log(
        db,
        f"Insurance submitted — {p.first_name} {p.last_name} "
        f"({INS_NAMES.get(body.provider, body.provider)})",
        CLR_PURPLE,
    )
    db.commit()
    db.refresh(p.bill)
    return _bill_to_schema(p.bill)


@app.post(
    "/api/billing/{patient_id}/insurance/approve",
    response_model=S.BillResponse,
    tags=["Billing"],
    summary="Approve insurance claim",
)
def approve_insurance(
    patient_id: str,
    user: Tuple = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    p = _get_patient_or_404(patient_id, db)
    if not p.bill or not p.bill.insurance_claim:
        raise HTTPException(400, "No insurance claim found")
    claim = p.bill.insurance_claim
    claim.status      = "Approved"
    claim.approved_at = datetime.utcnow()
    covered = min(
        round(p.bill.total_amount * claim.coverage_pct / 100),
        claim.coverage_amount,
    )
    p.bill.insurance_covered = covered
    p.bill.net_amount        = p.bill.total_amount - covered
    _log(db, f"Insurance approved — {p.first_name} {p.last_name} ({claim.provider_name})", CLR_SUCCESS)
    db.commit()
    db.refresh(p.bill)
    return _bill_to_schema(p.bill)


@app.post(
    "/api/billing/{patient_id}/settle",
    response_model=S.BillResponse,
    tags=["Billing"],
    summary="Confirm payment — marks bill SETTLED (irreversible)",
)
def settle_bill(
    patient_id: str,
    body: S.SettleRequest,
    user: Tuple = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    p = _get_patient_or_404(patient_id, db)
    if not p.bill or not p.bill.items:
        raise HTTPException(400, "No bill draft found. Call POST /api/billing/{id}/draft first.")
    if body.pay_method == "insurance":
        claim = p.bill.insurance_claim
        if not claim or claim.status != "Approved":
            raise HTTPException(400, "Insurance must be approved before settling via insurance.")

    p.bill.status     = "Settled"
    p.bill.pay_method = body.pay_method
    p.bill.settled_at = datetime.utcnow()

    net = p.bill.net_amount
    _log(db, f"Bill SETTLED — {p.first_name} {p.last_name} ₹{net:,.0f} via {body.pay_method}", CLR_SUCCESS)
    _push_notification(
        db, to_id=patient_id, to_role="patient",
        from_id="ADM001", from_name="Admin",
        title="Bill Settled",
        body=(
            f"Your hospital bill of ₹{net:,.0f} has been settled via {body.pay_method}."
            + (f" Insurance covered ₹{p.bill.insurance_covered:,.0f}." if p.bill.insurance_covered else "")
        ),
        priority="High", link_to="p-records", patient_id=patient_id,
    )
    db.commit()
    db.refresh(p.bill)
    return _bill_to_schema(p.bill)


# ═════════════════════════════════════════════════════════════
# 7. DIAGNOSES
# ═════════════════════════════════════════════════════════════

@app.get(
    "/api/patients/{patient_id}/diagnoses",
    response_model=List[S.DiagnosisResponse],
    tags=["Diagnoses"],
)
def get_diagnoses(
    patient_id: str,
    user: Tuple = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    role, uid = user
    p = _get_patient_or_404(patient_id, db)
    if role == "patient" and uid != patient_id:
        raise HTTPException(403, "Access denied")
    return [_dx_to_schema(d) for d in sorted(p.diagnoses, key=lambda x: x.created_at, reverse=True)]


@app.post(
    "/api/patients/{patient_id}/diagnoses",
    response_model=S.DiagnosisResponse,
    status_code=201,
    tags=["Diagnoses"],
    summary="Doctor saves diagnosis — nurse notified",
)
def add_diagnosis(
    patient_id: str,
    body: S.DiagnosisCreate,
    user: Tuple = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
):
    _, doc_id = user
    p   = _get_patient_or_404(patient_id, db)
    doc = _get_staff_or_404(doc_id, db)

    p.primary_dx = body.diagnosis
    p.severity   = body.severity

    dx = M.Diagnosis(
        id=f"D{uuid.uuid4().hex[:10]}",
        patient_id=patient_id, doctor_id=doc_id,
        diagnosis=body.diagnosis, severity=body.severity,
        clinical_notes=body.clinical_notes, treatment_plan=body.treatment_plan,
        labs_ordered=body.labs_ordered, follow_up_date=body.follow_up_date,
    )
    db.add(dx)
    _log(db, f"{doc.name} diagnosed {p.first_name} {p.last_name} — {body.diagnosis}", CLR_CYAN)
    _push_notification(
        db, to_id=p.nurse_id, to_role="nurse",
        from_id=doc_id, from_name=doc.name,
        title=f"New Orders: {p.first_name} {p.last_name}",
        body=(
            f"Diagnosis: {body.diagnosis}\nSeverity: {body.severity}"
            + (f"\nPlan: {body.treatment_plan}" if body.treatment_plan else "")
            + (f"\nLabs: {body.labs_ordered}"   if body.labs_ordered   else "")
        ),
        priority="High", link_to="n-orders", patient_id=patient_id,
    )
    db.commit()
    db.refresh(dx)
    return _dx_to_schema(dx)


# ═════════════════════════════════════════════════════════════
# 8. PRESCRIPTIONS
# ═════════════════════════════════════════════════════════════

@app.get(
    "/api/patients/{patient_id}/prescriptions",
    response_model=List[S.PrescriptionResponse],
    tags=["Prescriptions"],
)
def get_prescriptions(
    patient_id: str,
    user: Tuple = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    role, uid = user
    p = _get_patient_or_404(patient_id, db)
    if role == "patient" and uid != patient_id:
        raise HTTPException(403, "Access denied")
    return [_rx_to_schema(r) for r in p.prescriptions]


@app.post(
    "/api/patients/{patient_id}/prescriptions",
    response_model=S.PrescriptionResponse,
    status_code=201,
    tags=["Prescriptions"],
    summary="Doctor adds prescription — nurse notified",
)
def add_prescription(
    patient_id: str,
    body: S.PrescriptionCreate,
    user: Tuple = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
):
    _, doc_id = user
    p   = _get_patient_or_404(patient_id, db)
    doc = _get_staff_or_404(doc_id, db)

    rx = M.Prescription(
        id=f"RX{uuid.uuid4().hex[:10]}",
        patient_id=patient_id, doctor_id=doc_id,
        medicine=body.medicine, dosage=body.dosage, route=body.route,
        frequency=body.frequency, duration=body.duration,
        doctor_note=body.doctor_note,
    )
    db.add(rx)
    _log(db, f"Rx: {body.medicine} {body.dosage} → {p.first_name} {p.last_name}", CLR_CYAN)
    _push_notification(
        db, to_id=p.nurse_id, to_role="nurse",
        from_id=doc_id, from_name=doc.name,
        title=f"New Rx: {body.medicine} — {p.first_name} {p.last_name}",
        body=(
            f"Medicine: {body.medicine} {body.dosage}\n"
            f"Route: {body.route} | {body.frequency} | {body.duration}"
            + (f"\nDoctor's Note: {body.doctor_note}" if body.doctor_note else "")
        ),
        priority="High", link_to="n-meds", patient_id=patient_id,
    )
    db.commit()
    db.refresh(rx)
    return _rx_to_schema(rx)


# ═════════════════════════════════════════════════════════════
# 9. VITALS
# ═════════════════════════════════════════════════════════════

@app.get(
    "/api/patients/{patient_id}/vitals",
    response_model=List[S.VitalsResponse],
    tags=["Vitals"],
)
def get_vitals(
    patient_id: str,
    user: Tuple = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    role, uid = user
    p = _get_patient_or_404(patient_id, db)
    if role == "patient" and uid != patient_id:
        raise HTTPException(403, "Access denied")
    return [_vitals_to_schema(v) for v in sorted(p.vitals, key=lambda x: x.recorded_at, reverse=True)]


@app.post(
    "/api/patients/{patient_id}/vitals",
    response_model=S.VitalsCreateResponse,
    status_code=201,
    tags=["Vitals"],
    summary="Nurse records vitals — URGENT alert if critical values detected",
)
def record_vitals(
    patient_id: str,
    body: S.VitalsCreate,
    user: Tuple = Depends(require_role("nurse")),
    db: Session = Depends(get_db),
):
    """Critical thresholds: SpO₂ < 94 %, Temp > 38.5 °C, HR > 120 or < 50."""
    _, nurse_id = user
    p     = _get_patient_or_404(patient_id, db)
    nurse = _get_staff_or_404(nurse_id, db)

    is_crit = _is_vitals_critical(body.heart_rate, body.spo2, body.temperature)
    v = M.Vitals(
        id=f"V{uuid.uuid4().hex[:10]}",
        patient_id=patient_id, nurse_id=nurse_id,
        blood_pressure=body.blood_pressure,
        heart_rate=body.heart_rate, spo2=body.spo2, temperature=body.temperature,
        respiratory_rate=body.respiratory_rate, blood_sugar=body.blood_sugar,
        notes=body.notes, is_critical=is_crit,
    )
    db.add(v)
    _log(db, f"Vitals recorded for {p.first_name} {p.last_name} by {nurse.name}", CLR_CYAN)

    if body.alert_doctor:
        _push_notification(
            db, to_id=p.doctor_id, to_role="doctor",
            from_id=nurse_id, from_name=nurse.name,
            title=f"{'⚠️ ALERT — ' if is_crit else ''}Vitals: {p.first_name} {p.last_name}",
            body=(
                f"BP:{body.blood_pressure} | HR:{body.heart_rate}bpm | "
                f"SpO₂:{body.spo2}% | Temp:{body.temperature}°C"
                + (f" | RR:{body.respiratory_rate}/min" if body.respiratory_rate else "")
                + (f" | Sugar:{body.blood_sugar}mg/dL"  if body.blood_sugar       else "")
                + (f"\nNote: {body.notes}"               if body.notes             else "")
            ),
            priority="Urgent" if is_crit else "Normal",
            link_to="d-vitals", patient_id=patient_id,
        )
    db.commit()
    db.refresh(v)
    return S.VitalsCreateResponse(
        message="Vitals saved" + (" — URGENT alert sent to doctor!" if is_crit and body.alert_doctor else ""),
        vitals=_vitals_to_schema(v),
        is_critical=is_crit,
    )


# ═════════════════════════════════════════════════════════════
# 10. MEDICATIONS
# ═════════════════════════════════════════════════════════════

@app.get(
    "/api/patients/{patient_id}/medications",
    response_model=List[S.PrescriptionEnriched],
    tags=["Medications"],
    summary="Full medication list for nurse admin sheet",
)
def get_medications(
    patient_id: str,
    user: Tuple = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    role, uid = user
    p = _get_patient_or_404(patient_id, db)
    if role == "patient" and uid != patient_id:
        raise HTTPException(403, "Access denied")
    doc_name = p.doctor.name if p.doctor else "Unknown"
    return [
        S.PrescriptionEnriched(
            **_rx_to_schema(r).model_dump(),
            patient_name=f"{p.first_name} {p.last_name}",
            ward=p.ward, bed=p.bed_num,
            doctor_name=doc_name,
            diagnosis=p.primary_dx, severity=p.severity,
        )
        for r in p.prescriptions
    ]


@app.post(
    "/api/patients/{patient_id}/medications/{rx_id}/administer",
    response_model=S.PrescriptionResponse,
    tags=["Medications"],
    summary="Nurse marks medication given — notifies doctor",
)
def administer_medication(
    patient_id: str,
    rx_id: str,
    body: S.MedAdminRequest,
    user: Tuple = Depends(require_role("nurse")),
    db: Session = Depends(get_db),
):
    _, nurse_id = user
    p     = _get_patient_or_404(patient_id, db)
    nurse = _get_staff_or_404(nurse_id, db)

    rx = db.query(M.Prescription).filter(
        M.Prescription.id == rx_id,
        M.Prescription.patient_id == patient_id,
    ).first()
    if not rx:
        raise HTTPException(404, f"Prescription '{rx_id}' not found for this patient")
    if rx.is_given:
        raise HTTPException(400, "Medication has already been administered")

    given_at = body.given_at or datetime.utcnow()
    db.add(M.MedicationAdministration(
        id=f"MA{uuid.uuid4().hex[:10]}",
        prescription_id=rx_id, nurse_id=nurse_id,
        given=True, given_at=given_at, nurse_note=body.nurse_note,
    ))
    rx.is_given = True   # FIX #9 — was missing in original code

    report = "\n".join([
        "MEDICATION ADMINISTRATION REPORT", "─" * 32,
        f"Patient  : {p.first_name} {p.last_name} ({p.id})",
        f"Ward/Bed : {p.ward}/{p.bed_num or '—'}",
        f"Medicine : {rx.medicine} {rx.dosage}",
        f"Route    : {rx.route} | Freq: {rx.frequency}",
        f"Duration : {rx.duration}", "─" * 32,
        f"Administered at : {given_at.strftime('%d %b %Y, %I:%M %p')}",
        f"Administered by : {nurse.name}",
        f"Nurse Observations:\n{body.nurse_note}" if body.nurse_note else "No additional observations.",
    ])
    _log(db, f"{rx.medicine} administered to {p.first_name} {p.last_name} by {nurse.name}", CLR_SUCCESS)
    _push_notification(
        db, to_id=p.doctor_id, to_role="doctor",
        from_id=nurse_id, from_name=nurse.name,
        title=f"Med Given: {rx.medicine} — {p.first_name} {p.last_name}",
        body=report, priority="High", link_to="d-rx", patient_id=patient_id,
    )
    db.commit()
    db.refresh(rx)
    return _rx_to_schema(rx)


@app.post(
    "/api/patients/{patient_id}/medications/{rx_id}/update",
    response_model=S.MessageResponse,
    tags=["Medications"],
    summary="Nurse sends medication update note to doctor",
)
def nurse_medication_update(
    patient_id: str,
    rx_id: str,
    body: S.NurseUpdateRequest,
    user: Tuple = Depends(require_role("nurse")),
    db: Session = Depends(get_db),
):
    _, nurse_id = user
    p     = _get_patient_or_404(patient_id, db)
    nurse = _get_staff_or_404(nurse_id, db)

    rx = db.query(M.Prescription).filter(
        M.Prescription.id == rx_id,
        M.Prescription.patient_id == patient_id,
    ).first()
    if not rx:
        raise HTTPException(404, f"Prescription '{rx_id}' not found")

    adm = rx.administration
    status_line = (
        f"Administered at {adm.given_at.strftime('%d %b %Y, %I:%M %p')}"
        if adm and adm.given else "Pending"
    )
    update_body = (
        f"{body.update_type}\n{'─' * 20}\n"
        f"Medicine: {rx.medicine} {rx.dosage}\n"
        f"Patient: {p.first_name} {p.last_name} ({p.id})\n"
        f"Ward/Bed: {p.ward}/{p.bed_num or '—'}\n"
        f"Status: {status_line}\n\nNurse Note:\n{body.message}"
    )
    doc_name = p.doctor.name if p.doctor else "Doctor"
    _push_notification(
        db, to_id=p.doctor_id, to_role="doctor",
        from_id=nurse_id, from_name=nurse.name,
        title=f"Nurse Update: {body.update_type} | {p.first_name} {p.last_name}",
        body=update_body, priority="High", link_to="d-rx", patient_id=patient_id,
    )
    _log(db, f"Nurse update → {doc_name} re: {rx.medicine} for {p.first_name} {p.last_name}", CLR_CYAN)
    db.commit()
    return S.MessageResponse(message=f"Update sent to {doc_name}")


# ═════════════════════════════════════════════════════════════
# 11. NOTIFICATIONS
#
# ROUTE ORDER — FIX #6 / #7 / #8:
#   Literal sub-paths MUST come before /{notif_id}/read,
#   otherwise FastAPI matches "unread-count", "read-all", "send"
#   as notif_id values and returns 404 / method-not-allowed.
#
#   Correct order:
#     GET  /api/notifications/unread-count   ← literal
#     POST /api/notifications/read-all       ← literal
#     POST /api/notifications/send           ← literal
#     GET  /api/notifications                ← collection
#     DELETE /api/notifications              ← collection
#     POST /api/notifications/{notif_id}/read ← parameterised (last)
# ═════════════════════════════════════════════════════════════

@app.get(
    "/api/notifications/unread-count",
    tags=["Notifications"],
    summary="Bell-badge count — poll every 30 s from the frontend",
)
def unread_count(
    user: Tuple = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    role, uid = user
    count = db.query(M.Notification).filter(
        (M.Notification.to_id   == uid)  |
        (M.Notification.to_role == role) |
        (M.Notification.to_role == "all"),
        M.Notification.is_read == False,  # noqa: E712
    ).count()
    return {"unread": count}


@app.post(
    "/api/notifications/read-all",
    response_model=S.MessageResponse,
    tags=["Notifications"],
)
def mark_all_read(
    user: Tuple = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    role, uid = user
    updated = db.query(M.Notification).filter(
        (M.Notification.to_id   == uid)  |
        (M.Notification.to_role == role) |
        (M.Notification.to_role == "all"),
        M.Notification.is_read == False,  # noqa: E712
    ).all()
    for n in updated:
        n.is_read = True
    db.commit()
    return S.MessageResponse(message=f"{len(updated)} notifications marked as read")


@app.post(
    "/api/notifications/send",
    response_model=S.MessageResponse,
    status_code=201,
    tags=["Notifications"],
)
def send_notification(
    body: S.NotificationSend,
    user: Tuple = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    _, uid = user
    _push_notification(
        db, to_id=None, to_role=body.to_role,
        from_id=uid, from_name="Admin",
        title=body.title, body=body.body,
        priority=body.priority, link_to=body.link_to or "",
    )
    _log(db, f"Notification sent: \"{body.title}\" → {body.to_role}", CLR_PURPLE)
    db.commit()
    return S.MessageResponse(message=f"Notification sent to {body.to_role}")


@app.get(
    "/api/notifications",
    response_model=List[S.NotificationResponse],
    tags=["Notifications"],
)
def get_notifications(
    unread_only: bool = Query(False),
    user: Tuple = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    role, uid = user
    q = db.query(M.Notification).filter(
        (M.Notification.to_id   == uid)  |
        (M.Notification.to_role == role) |
        (M.Notification.to_role == "all")
    )
    if unread_only:
        q = q.filter(M.Notification.is_read == False)  # noqa: E712
    return [_notif_to_schema(n) for n in q.order_by(M.Notification.created_at.desc()).all()]


@app.delete(
    "/api/notifications",
    response_model=S.MessageResponse,
    tags=["Notifications"],
)
def clear_notifications(
    user: Tuple = Depends(require_role("admin", "doctor", "nurse")),
    db: Session = Depends(get_db),
):
    db.query(M.Notification).delete()
    db.commit()
    return S.MessageResponse(message="All notifications cleared")


# ── Parameterised — registered LAST in this group ────────────
@app.post(
    "/api/notifications/{notif_id}/read",
    response_model=S.MessageResponse,
    tags=["Notifications"],
)
def mark_read(
    notif_id: str,
    user: Tuple = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    n = db.query(M.Notification).filter(M.Notification.id == notif_id).first()
    if not n:
        raise HTTPException(404, "Notification not found")
    n.is_read = True
    db.commit()
    return S.MessageResponse(message="Marked as read")


# ═════════════════════════════════════════════════════════════
# 12. DASHBOARD
# ═════════════════════════════════════════════════════════════

@app.get(
    "/api/dashboard/admin",
    response_model=S.AdminDashboard,
    tags=["Dashboard"],
)
def admin_dashboard(
    user: Tuple = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    admitted    = db.query(M.Patient).filter(M.Patient.status == "admitted",    M.Patient.waiting_bed == False).count()  # noqa: E712
    discharged  = db.query(M.Patient).filter(M.Patient.status == "discharged").count()
    critical    = db.query(M.Patient).filter(M.Patient.status == "admitted",    M.Patient.severity == "critical").count()
    waiting     = db.query(M.Patient).filter(M.Patient.waiting_bed == True).count()   # noqa: E712
    free_beds   = db.query(M.Bed).filter(M.Bed.status == "free").count()
    total_beds  = db.query(M.Bed).count()
    total_staff = db.query(M.Staff).count()
    doctors     = db.query(M.Staff).filter(M.Staff.role == "Doctor").count()
    nurses      = db.query(M.Staff).filter(M.Staff.role == "Nurse").count()
    settled     = db.query(M.Bill).filter(M.Bill.status == "Settled").count()
    recent_acts = db.query(M.ActivityLog).order_by(M.ActivityLog.created_at.desc()).limit(15).all()

    return S.AdminDashboard(
        admitted=admitted, discharged=discharged, critical=critical,
        waiting=waiting, free_beds=free_beds, total_beds=total_beds,
        total_staff=total_staff, doctors=doctors, nurses=nurses,
        settled_bills=settled,
        recent_activity=[
            S.ActivityItem(text=a.text, color=a.color, created_at=a.created_at)
            for a in recent_acts
        ],
    )


@app.get(
    "/api/dashboard/doctor",
    response_model=S.DoctorDashboard,
    tags=["Dashboard"],
    summary="Doctor's own dashboard — identity from Bearer token",
)
def doctor_dashboard(
    user: Tuple = Depends(require_role("doctor")),
    db: Session = Depends(get_db),
):
    _, doctor_id = user
    my_pts = db.query(M.Patient).filter(
        M.Patient.doctor_id == doctor_id,
        M.Patient.status    == "admitted",
    ).all()
    unread = db.query(M.Notification).filter(
        (M.Notification.to_id   == doctor_id) |
        (M.Notification.to_role == "doctor"),
        M.Notification.is_read == False,  # noqa: E712
    ).count()
    return S.DoctorDashboard(
        my_patients=len(my_pts),
        critical=sum(1 for p in my_pts if p.severity == "critical"),
        total_vitals=sum(len(p.vitals) for p in my_pts),
        unread_notifications=unread,
        patients=[_patient_to_schema(p) for p in my_pts],
    )


@app.get(
    "/api/dashboard/nurse",
    response_model=S.NurseDashboard,
    tags=["Dashboard"],
    summary="Nurse's own dashboard — identity from Bearer token",
)
def nurse_dashboard(
    user: Tuple = Depends(require_role("nurse")),
    db: Session = Depends(get_db),
):
    _, nurse_id = user
    my_pts = db.query(M.Patient).filter(
        M.Patient.nurse_id == nurse_id,
        M.Patient.status   == "admitted",
    ).all()
    unread = db.query(M.Notification).filter(
        (M.Notification.to_id   == nurse_id) |
        (M.Notification.to_role == "nurse"),
        M.Notification.is_read == False,  # noqa: E712
    ).count()
    return S.NurseDashboard(
        my_patients=len(my_pts),
        critical=sum(1 for p in my_pts if p.severity == "critical"),
        pending_meds=sum(
            sum(1 for rx in p.prescriptions if not rx.is_given) for p in my_pts
        ),
        unread_notifications=unread,
        patients=[_patient_to_schema(p) for p in my_pts],
    )


@app.get("/api/activity", tags=["Dashboard"])
def activity_log(
    limit: int = Query(20, le=80),
    user: Tuple = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    logs = db.query(M.ActivityLog).order_by(M.ActivityLog.created_at.desc()).limit(limit).all()
    return [{"text": a.text, "color": a.color, "created_at": a.created_at} for a in logs]