"""
schemas.py — Pydantic Request & Response Schemas for MediCare Hub
==================================================================
Organised by domain:
  Auth        — login request/response
  Staff       — create, update, status toggle, response
  Patient     — admit, discharge, transfer, detail response
  Bed         — create, status update, assign, summary
  Billing     — bill draft, insurance, settle, item, response
  Diagnosis   — create, response
  Prescription— create, response
  Vitals      — create, response
  Medications — administer, nurse update, enriched response
  Notification— send, response
  Dashboard   — admin, doctor, nurse summary responses
  Transfer    — create, response
"""

from __future__ import annotations

from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field, field_validator


# ─────────────────────────────────────────────────────────────
# Shared / Reusable
# ─────────────────────────────────────────────────────────────

class MessageResponse(BaseModel):
    """Generic success message wrapper."""
    message: str


# ─────────────────────────────────────────────────────────────
# AUTH
# ─────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    role: str = Field(
        ...,
        description="Role to log in as: admin | doctor | nurse | patient",
        examples=["doctor"],
    )
    staff_id: Optional[str] = Field(
        None,
        description="Staff ID required when role is 'doctor' or 'nurse'",
        examples=["DR001"],
    )
    patient_id: Optional[str] = Field(
        None,
        description="Patient ID required when role is 'patient'",
        examples=["P-1001"],
    )

    @field_validator("role")
    @classmethod
    def role_must_be_valid(cls, v: str) -> str:
        allowed = {"admin", "doctor", "nurse", "patient"}
        if v.lower() not in allowed:
            raise ValueError(f"role must be one of {allowed}")
        return v.lower()


class LoginResponse(BaseModel):
    token: str       = Field(..., description="Bearer token — include in Authorization header")
    role: str
    id: str
    name: str
    dept: Optional[str] = None

    model_config = {"from_attributes": True}


class StaffLoginOption(BaseModel):
    id: str
    name: str
    dept: str
    status: str

    model_config = {"from_attributes": True}


class PatientLoginOption(BaseModel):
    id: str
    name: str
    status: str
    dx: str

    model_config = {"from_attributes": True}


# ─────────────────────────────────────────────────────────────
# STAFF
# ─────────────────────────────────────────────────────────────

class StaffCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100, examples=["Dr. Arun Kumar"])
    role: str = Field(
        ...,
        description="Doctor | Nurse | Pharmacist | Lab Technician | Receptionist | Admin",
        examples=["Doctor"],
    )
    dept: str = Field(..., min_length=2, max_length=100, examples=["Cardiology"])
    email: Optional[EmailStr] = Field(None, examples=["arun@medicare.com"])
    ph: Optional[str] = Field(None, max_length=20, examples=["+91 98765 43210"])
    status: str = Field(default="On Duty", examples=["On Duty"])
    username: Optional[str] = Field(
        None, min_length=3, max_length=50,
        description="Required for Doctor / Nurse — used for portal login",
        examples=["drarun"],
    )
    password: Optional[str] = Field(
        None, min_length=4, max_length=100,
        description="Required for Doctor / Nurse",
        examples=["doc123"],
    )

    @field_validator("role")
    @classmethod
    def role_valid(cls, v: str) -> str:
        allowed = {"Doctor", "Nurse", "Pharmacist", "Lab Technician", "Receptionist", "Admin"}
        if v not in allowed:
            raise ValueError(f"role must be one of {allowed}")
        return v

    @field_validator("status")
    @classmethod
    def status_valid(cls, v: str) -> str:
        if v not in {"On Duty", "Off Duty"}:
            raise ValueError("status must be 'On Duty' or 'Off Duty'")
        return v


class StaffStatusUpdate(BaseModel):
    status: str = Field(..., description="On Duty | Off Duty", examples=["Off Duty"])

    @field_validator("status")
    @classmethod
    def status_valid(cls, v: str) -> str:
        if v not in {"On Duty", "Off Duty"}:
            raise ValueError("status must be 'On Duty' or 'Off Duty'")
        return v


class StaffResponse(BaseModel):
    id: str
    name: str
    role: str
    dept: str
    email: Optional[str] = None
    ph: Optional[str] = None
    status: str
    username: Optional[str] = None
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


# ─────────────────────────────────────────────────────────────
# BED
# ─────────────────────────────────────────────────────────────

class BedCreate(BaseModel):
    ward: str = Field(..., examples=["Recovery Ward"])
    num: str  = Field(..., description="Unique bed number", examples=["RC-07"])
    status: str = Field(default="free", examples=["free"])

    @field_validator("status")
    @classmethod
    def status_valid(cls, v: str) -> str:
        if v not in {"free", "occ", "maint"}:
            raise ValueError("status must be free | occ | maint")
        return v


class BedStatusUpdate(BaseModel):
    status: str = Field(..., description="free | occ | maint", examples=["maint"])

    @field_validator("status")
    @classmethod
    def status_valid(cls, v: str) -> str:
        if v not in {"free", "occ", "maint"}:
            raise ValueError("status must be free | occ | maint")
        return v


class BedAssignRequest(BaseModel):
    patient_id: str = Field(..., description="Waiting-list patient ID to assign", examples=["P-1007"])


class BedResponse(BaseModel):
    id: Optional[int] = None
    ward: str
    num: str
    status: str

    model_config = {"from_attributes": True}


class BedWardSummary(BaseModel):
    ward: str
    total: int
    free: int
    occ: int
    maint: int

    model_config = {"from_attributes": True}


# ─────────────────────────────────────────────────────────────
# PATIENT
# ─────────────────────────────────────────────────────────────

class AdmitPatientRequest(BaseModel):
    first_name: str = Field(..., min_length=1, max_length=60, examples=["Priya"])
    last_name:  str = Field(..., min_length=1, max_length=60, examples=["Rajan"])
    age:        int = Field(..., ge=0, le=130, examples=[45])
    gender:     str = Field(..., description="M | F | O", examples=["F"])
    blood_group: Optional[str] = Field(None, max_length=5, examples=["A+"])
    email:       Optional[EmailStr] = Field(None, examples=["priya.rajan@email.com"])
    phone:       Optional[str] = Field(None, max_length=20, examples=["+91 98765 00001"])
    emergency_name:  Optional[str] = Field(None, max_length=100, examples=["Rajan (Husband)"])
    emergency_phone: Optional[str] = Field(None, max_length=20, examples=["+91 98765 00002"])
    primary_dx:  str = Field(..., min_length=2, max_length=200, examples=["Dengue Fever"])
    severity:    str = Field(..., description="critical | moderate | stable", examples=["moderate"])
    room_type:   str = Field(..., examples=["General Ward"])
    doctor_id:   str = Field(..., description="Doctor staff ID — must exist in staff directory", examples=["DR001"])
    nurse_id:    str = Field(..., description="Nurse staff ID — must exist in staff directory",  examples=["NR002"])
    notes:       Optional[str] = Field(None, examples=["Admitted via OPD."])

    @field_validator("gender")
    @classmethod
    def gender_valid(cls, v: str) -> str:
        if v.upper() not in {"M", "F", "O"}:
            raise ValueError("gender must be M | F | O")
        return v.upper()

    @field_validator("severity")
    @classmethod
    def severity_valid(cls, v: str) -> str:
        if v.lower() not in {"critical", "moderate", "stable"}:
            raise ValueError("severity must be critical | moderate | stable")
        return v.lower()


class PatientResponse(BaseModel):
    id: str
    first_name: str
    last_name: str
    age: int
    gender: str
    blood_group: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    emergency_name: Optional[str] = None
    emergency_phone: Optional[str] = None
    primary_dx: str
    severity: str
    status: str
    room_type: str
    ward: Optional[str] = None
    bed_num: Optional[str] = None
    waiting_bed: bool = False
    admitted_on: Optional[date] = None
    discharged_on: Optional[date] = None
    doctor_id: str
    nurse_id: str
    notes: Optional[str] = None

    model_config = {"from_attributes": True}


class AdmitResponse(BaseModel):
    message: str
    patient: PatientResponse
    assigned_doctor: str
    assigned_nurse: str
    waiting: bool


class DischargeResponse(BaseModel):
    message: str
    patient: PatientResponse


# ─────────────────────────────────────────────────────────────
# TRANSFER
# ─────────────────────────────────────────────────────────────

class TransferRequest(BaseModel):
    new_ward: str = Field(
        ...,
        description="Target ward/room type",
        examples=["Recovery Ward"],
    )
    new_bed: str = Field(
        ...,
        description="Specific free bed number in the new ward",
        examples=["RC-03"],
    )
    reason: str = Field(
        ...,
        description="Reason for the transfer",
        examples=["Recovery — step down to lower care"],
    )
    notes: Optional[str] = Field(
        None,
        description="Additional clinical notes about the transfer",
        examples=["Patient vitals stable. Stepping down from ICU."],
    )


class TransferRecord(BaseModel):
    id: str
    patient_id: str
    from_ward: str
    from_bed: str
    to_ward: str
    to_bed: str
    reason: str
    notes: Optional[str] = None
    authorised_by: str
    transferred_at: datetime

    model_config = {"from_attributes": True}


class TransferResponse(BaseModel):
    message: str
    transfer_record: TransferRecord
    patient: PatientResponse


# ─────────────────────────────────────────────────────────────
# BILLING
# ─────────────────────────────────────────────────────────────

class BillItemSchema(BaseModel):
    name:   str   = Field(..., min_length=1, max_length=150, examples=["Room charges (3 days)"])
    amount: float = Field(..., gt=0, examples=[4500.0])


class BillDraftRequest(BaseModel):
    items:      List[BillItemSchema] = Field(..., min_length=1)
    pay_method: str = Field(default="cash", examples=["cash"])

    @field_validator("pay_method")
    @classmethod
    def pay_method_valid(cls, v: str) -> str:
        allowed = {"cash", "gpay", "card", "netbank", "insurance"}
        if v.lower() not in allowed:
            raise ValueError(f"pay_method must be one of {allowed}")
        return v.lower()


class InsuranceClaimRequest(BaseModel):
    provider: str = Field(
        ...,
        description="Insurance provider code: star | lic | niva | hdfc | united",
        examples=["star"],
    )
    policy_number:   str   = Field(..., min_length=3, max_length=50,  examples=["SH-2024-12345678"])
    holder_name:     Optional[str] = Field(None, max_length=100, examples=["Priya Rajan"])
    coverage_amount: float = Field(..., gt=0, examples=[50000.0])
    coverage_pct:    float = Field(default=80.0, ge=0, le=100, examples=[80.0])
    notes:           Optional[str] = Field(None, examples=["Pre-auth: PA-00123"])

    @field_validator("provider")
    @classmethod
    def provider_valid(cls, v: str) -> str:
        allowed = {"star", "lic", "niva", "hdfc", "united"}
        if v.lower() not in allowed:
            raise ValueError(f"provider must be one of {allowed}")
        return v.lower()


class SettleRequest(BaseModel):
    pay_method: str = Field(..., examples=["cash"])

    @field_validator("pay_method")
    @classmethod
    def pay_method_valid(cls, v: str) -> str:
        allowed = {"cash", "gpay", "card", "netbank", "insurance"}
        if v.lower() not in allowed:
            raise ValueError(f"pay_method must be one of {allowed}")
        return v.lower()


class InsuranceClaimResponse(BaseModel):
    provider: str
    provider_name: str
    policy_number: str
    holder_name: Optional[str] = None
    coverage_amount: float
    coverage_pct: float
    notes: Optional[str] = None
    status: str
    submitted_at: Optional[datetime] = None
    approved_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class BillResponse(BaseModel):
    id: str
    patient_id: str
    status: str
    pay_method: Optional[str] = None
    total_amount: float
    insurance_covered: float
    net_amount: float
    items: List[BillItemSchema] = []
    insurance_claim: Optional[InsuranceClaimResponse] = None
    generated_at: Optional[datetime] = None
    settled_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class SettledBillSummary(BaseModel):
    id: str
    patient_id: str
    patient_name: str
    total_amount: float
    insurance_covered: float
    net_amount: float
    pay_method: Optional[str] = None
    settled_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


# ─────────────────────────────────────────────────────────────
# DIAGNOSIS
# ─────────────────────────────────────────────────────────────

class DiagnosisCreate(BaseModel):
    diagnosis: str = Field(
        ..., min_length=2, max_length=300,
        examples=["Type 2 Diabetes Mellitus — uncontrolled"],
    )
    severity: str = Field(..., description="critical | moderate | stable", examples=["moderate"])
    clinical_notes:  Optional[str] = Field(None, examples=["HbA1c elevated. Fasting glucose 220."])
    treatment_plan:  Optional[str] = Field(None, examples=["Start Metformin 500mg. Low-carb diet."])
    labs_ordered:    Optional[str] = Field(None, examples=["HbA1c, fasting glucose, lipid panel"])
    follow_up_date:  Optional[date] = Field(None, examples=["2026-04-15"])

    @field_validator("severity")
    @classmethod
    def severity_valid(cls, v: str) -> str:
        if v.lower() not in {"critical", "moderate", "stable"}:
            raise ValueError("severity must be critical | moderate | stable")
        return v.lower()


class DiagnosisResponse(BaseModel):
    id: str
    patient_id: str
    doctor_id: str
    diagnosis: str
    severity: str
    clinical_notes: Optional[str] = None
    treatment_plan: Optional[str] = None
    labs_ordered: Optional[str] = None
    follow_up_date: Optional[date] = None
    created_at: datetime

    model_config = {"from_attributes": True}


# ─────────────────────────────────────────────────────────────
# PRESCRIPTION
# ─────────────────────────────────────────────────────────────

class PrescriptionCreate(BaseModel):
    medicine:    str = Field(..., min_length=1, max_length=150, examples=["Metformin"])
    dosage:      str = Field(..., min_length=1, max_length=50,  examples=["500mg"])
    route:       str = Field(default="Oral", examples=["Oral"])
    frequency:   str = Field(..., min_length=1, max_length=50,  examples=["Twice daily"])
    duration:    str = Field(..., min_length=1, max_length=50,  examples=["30 days"])
    doctor_note: Optional[str] = Field(None, examples=["Take after meals."])

    @field_validator("route")
    @classmethod
    def route_valid(cls, v: str) -> str:
        allowed = {"Oral", "IV", "IM", "Topical", "Inhalation", "Sublingual", "Rectal"}
        if v not in allowed:
            raise ValueError(f"route must be one of {allowed}")
        return v


class MedAdminResponse(BaseModel):
    id: str
    given: bool
    given_at: Optional[datetime] = None
    nurse_note: Optional[str] = None

    model_config = {"from_attributes": True}


class PrescriptionResponse(BaseModel):
    id: str
    patient_id: str
    doctor_id: str
    medicine: str
    dosage: str
    route: str
    frequency: str
    duration: str
    doctor_note: Optional[str] = None
    prescribed_at: datetime
    is_given: bool = False
    administration: Optional[MedAdminResponse] = None

    model_config = {"from_attributes": True}


class PrescriptionEnriched(PrescriptionResponse):
    """Used by nurse Administer Meds page — includes patient and doctor context."""
    patient_name: str
    ward: Optional[str] = None
    bed: Optional[str] = None
    doctor_name: str
    diagnosis: str
    severity: str


# ─────────────────────────────────────────────────────────────
# VITALS
# ─────────────────────────────────────────────────────────────

class VitalsCreate(BaseModel):
    blood_pressure:   str   = Field(..., examples=["120/80"])
    heart_rate:       int   = Field(..., ge=0, le=300, examples=[82])
    spo2:             int   = Field(..., ge=0, le=100, description="Oxygen saturation %", examples=[97])
    temperature:      float = Field(..., ge=30.0, le=45.0, description="Body temperature °C", examples=[37.2])
    respiratory_rate: Optional[int]   = Field(None, ge=0, le=80,  examples=[16])
    blood_sugar:      Optional[float] = Field(None, ge=0, le=2000, description="mg/dL", examples=[105.0])
    notes:            Optional[str]   = Field(None, examples=["Patient appears comfortable."])
    alert_doctor:     bool = Field(default=True, description="Send alert to doctor if critical values detected")


class VitalsResponse(BaseModel):
    id: str
    patient_id: str
    nurse_id: Optional[str] = None
    blood_pressure: str
    heart_rate: int
    spo2: int
    temperature: float
    respiratory_rate: Optional[int] = None
    blood_sugar: Optional[float] = None
    notes: Optional[str] = None
    is_critical: bool = False
    recorded_at: datetime

    model_config = {"from_attributes": True}


class VitalsCreateResponse(BaseModel):
    message: str
    vitals: VitalsResponse
    is_critical: bool


# ─────────────────────────────────────────────────────────────
# MEDICATION ADMINISTRATION
# ─────────────────────────────────────────────────────────────

class MedAdminRequest(BaseModel):
    given_at:   Optional[datetime] = Field(
        None,
        description="Time medication was given (defaults to now)",
        examples=["2026-03-20T10:30:00"],
    )
    nurse_note: Optional[str] = Field(
        None,
        description="Nurse observations (sent as report to doctor)",
        examples=["Patient tolerated well. No adverse effects."],
    )


class NurseUpdateRequest(BaseModel):
    update_type: str = Field(
        ...,
        description="Type of update being sent to the doctor",
        examples=["Side Effect Observed"],
    )
    message: str = Field(
        ..., min_length=5,
        examples=["Patient reported mild nausea 30 minutes after administration."],
    )

    @field_validator("update_type")
    @classmethod
    def update_type_valid(cls, v: str) -> str:
        allowed = {
            "Progress Update", "Side Effect Observed", "Patient Refused Medication",
            "Dosage Query", "Vitals Change After Medication",
            "Medication Given Successfully", "Other",
        }
        if v not in allowed:
            raise ValueError(f"update_type must be one of: {allowed}")
        return v


# ─────────────────────────────────────────────────────────────
# NOTIFICATIONS
# ─────────────────────────────────────────────────────────────

class NotificationSend(BaseModel):
    to_role: str = Field(
        ...,
        description="all | admin | doctor | nurse | patient",
        examples=["nurse"],
    )
    title:    str  = Field(..., min_length=1, max_length=200, examples=["Ward round at 9 AM"])
    body:     str  = Field(..., min_length=1,                 examples=["All nurses please report to ICU by 9 AM."])
    priority: str  = Field(default="Normal", examples=["High"])
    link_to:  Optional[str] = Field(None, description="Frontend page to navigate on click", examples=["n-dash"])

    @field_validator("to_role")
    @classmethod
    def to_role_valid(cls, v: str) -> str:
        if v not in {"all", "admin", "doctor", "nurse", "patient"}:
            raise ValueError("to_role must be all | admin | doctor | nurse | patient")
        return v

    @field_validator("priority")
    @classmethod
    def priority_valid(cls, v: str) -> str:
        if v not in {"Normal", "High", "Urgent"}:
            raise ValueError("priority must be Normal | High | Urgent")
        return v


class NotificationResponse(BaseModel):
    id: str
    to_id: Optional[str] = None
    to_role: str
    from_id: Optional[str] = None
    from_name: str
    title: str
    body: str
    priority: str
    is_read: bool
    link_to: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


# ─────────────────────────────────────────────────────────────
# DASHBOARD
# ─────────────────────────────────────────────────────────────

class ActivityItem(BaseModel):
    text: str
    color: str
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class AdminDashboard(BaseModel):
    admitted: int
    discharged: int
    critical: int
    waiting: int
    free_beds: int
    total_beds: int
    total_staff: int
    doctors: int
    nurses: int
    settled_bills: int
    recent_activity: List[ActivityItem]


class DoctorDashboard(BaseModel):
    my_patients: int
    critical: int
    total_vitals: int
    unread_notifications: int
    patients: List[PatientResponse]


class NurseDashboard(BaseModel):
    my_patients: int
    critical: int
    pending_meds: int
    unread_notifications: int
    patients: List[PatientResponse]