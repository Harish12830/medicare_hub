"""
models.py — SQLAlchemy ORM Models for MediCare Hub
MySQL-compatible: all columns use String/Text/Integer/Float/Boolean/Date/DateTime.
No SAEnum used — avoids MySQL ENUM type issues.
"""

from __future__ import annotations
from datetime import datetime, date
import enum

from sqlalchemy import (
    Boolean, Column, Date, DateTime, Float,
    ForeignKey, Integer, String, Text,
)
from sqlalchemy.orm import DeclarativeBase, relationship


# ── Base ──────────────────────────────────────────────────────
class Base(DeclarativeBase):
    pass


# ── Python Enums (app logic only, NOT stored as MySQL ENUM) ───
class StaffRole(str, enum.Enum):
    doctor       = "Doctor"
    nurse        = "Nurse"
    pharmacist   = "Pharmacist"
    lab_tech     = "Lab Technician"
    receptionist = "Receptionist"
    admin        = "Admin"

class StaffStatus(str, enum.Enum):
    on_duty  = "On Duty"
    off_duty = "Off Duty"

class Severity(str, enum.Enum):
    critical = "critical"
    moderate = "moderate"
    stable   = "stable"

class PatientStatus(str, enum.Enum):
    admitted   = "admitted"
    discharged = "discharged"

class BedStatus(str, enum.Enum):
    free  = "free"
    occ   = "occ"
    maint = "maint"

class BillStatus(str, enum.Enum):
    pending = "Pending Payment"
    settled = "Settled"

class NotifPriority(str, enum.Enum):
    normal = "Normal"
    high   = "High"
    urgent = "Urgent"

class InsuranceStatus(str, enum.Enum):
    pending  = "Pending Verification"
    approved = "Approved"
    rejected = "Rejected"

class DrugRoute(str, enum.Enum):
    oral       = "Oral"
    iv         = "IV"
    im         = "IM"
    topical    = "Topical"
    inhalation = "Inhalation"
    sublingual = "Sublingual"
    rectal     = "Rectal"


# ── Staff ─────────────────────────────────────────────────────
class Staff(Base):
    __tablename__ = "staff"

    id         = Column(String(20),  primary_key=True)
    name       = Column(String(100), nullable=False)
    role       = Column(String(30),  nullable=False)        # Doctor / Nurse / etc.
    dept       = Column(String(100), nullable=False)
    email      = Column(String(120), nullable=True,  unique=True)
    ph         = Column(String(20),  nullable=True)
    status     = Column(String(20),  nullable=False, default="On Duty")
    username   = Column(String(50),  nullable=True,  unique=True)
    password   = Column(String(100), nullable=True)
    created_at = Column(DateTime,    nullable=False, default=datetime.utcnow)

    patients_as_doctor = relationship("Patient", back_populates="doctor", foreign_keys="Patient.doctor_id")
    patients_as_nurse  = relationship("Patient", back_populates="nurse",  foreign_keys="Patient.nurse_id")
    diagnoses          = relationship("Diagnosis",    back_populates="doctor")
    prescriptions      = relationship("Prescription", back_populates="doctor")
    vitals_recorded    = relationship("Vitals",       back_populates="recorded_by_staff")


# ── Bed ───────────────────────────────────────────────────────
class Bed(Base):
    __tablename__ = "beds"

    id         = Column(Integer,    primary_key=True, autoincrement=True)
    ward       = Column(String(60), nullable=False)
    num        = Column(String(20), nullable=False, unique=True)
    status     = Column(String(10), nullable=False, default="free")  # free/occ/maint
    created_at = Column(DateTime,   nullable=False, default=datetime.utcnow)

    patient = relationship("Patient", back_populates="bed_obj", uselist=False)


# ── Patient ───────────────────────────────────────────────────
class Patient(Base):
    __tablename__ = "patients"

    id              = Column(String(10),  primary_key=True)
    first_name      = Column(String(60),  nullable=False)
    last_name       = Column(String(60),  nullable=False)
    age             = Column(Integer,     nullable=False)
    gender          = Column(String(1),   nullable=False)
    blood_group     = Column(String(5),   nullable=True)
    email           = Column(String(120), nullable=True)
    phone           = Column(String(20),  nullable=True)
    emergency_name  = Column(String(100), nullable=True)
    emergency_phone = Column(String(20),  nullable=True)

    primary_dx   = Column(String(200), nullable=False)
    severity     = Column(String(20),  nullable=False, default="moderate")
    notes        = Column(Text,        nullable=True)

    status       = Column(String(20),  nullable=False, default="admitted")
    room_type    = Column(String(60),  nullable=False)
    ward         = Column(String(60),  nullable=True)
    bed_num      = Column(String(20),  ForeignKey("beds.num"),    nullable=True)
    waiting_bed  = Column(Boolean,     nullable=False, default=False)
    admitted_on  = Column(Date,        nullable=False, default=date.today)
    discharged_on= Column(Date,        nullable=True)

    doctor_id    = Column(String(20),  ForeignKey("staff.id"),    nullable=False)
    nurse_id     = Column(String(20),  ForeignKey("staff.id"),    nullable=False)

    created_at   = Column(DateTime,    nullable=False, default=datetime.utcnow)
    updated_at   = Column(DateTime,    nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    doctor        = relationship("Staff", back_populates="patients_as_doctor", foreign_keys=[doctor_id])
    nurse         = relationship("Staff", back_populates="patients_as_nurse",  foreign_keys=[nurse_id])
    bed_obj       = relationship("Bed",   back_populates="patient",             foreign_keys=[bed_num])

    vitals        = relationship("Vitals",                  back_populates="patient", cascade="all, delete-orphan", order_by="Vitals.recorded_at")
    diagnoses     = relationship("Diagnosis",               back_populates="patient", cascade="all, delete-orphan", order_by="Diagnosis.created_at")
    prescriptions = relationship("Prescription",            back_populates="patient", cascade="all, delete-orphan", order_by="Prescription.prescribed_at")
    transfers     = relationship("PatientTransfer",         back_populates="patient", cascade="all, delete-orphan", order_by="PatientTransfer.transferred_at")
    bill          = relationship("Bill",                    back_populates="patient", uselist=False, cascade="all, delete-orphan")
    notifications = relationship("Notification",            back_populates="patient", cascade="all, delete-orphan")


# ── Vitals ────────────────────────────────────────────────────
class Vitals(Base):
    __tablename__ = "vitals"

    id               = Column(String(20), primary_key=True)
    patient_id       = Column(String(10), ForeignKey("patients.id"), nullable=False)
    nurse_id         = Column(String(20), ForeignKey("staff.id"),    nullable=True)

    blood_pressure   = Column(String(15), nullable=False)
    heart_rate       = Column(Integer,    nullable=False)
    spo2             = Column(Integer,    nullable=False)
    temperature      = Column(Float,      nullable=False)
    respiratory_rate = Column(Integer,    nullable=True)
    blood_sugar      = Column(Float,      nullable=True)
    notes            = Column(Text,       nullable=True)
    is_critical      = Column(Boolean,    nullable=False, default=False)
    recorded_at      = Column(DateTime,   nullable=False, default=datetime.utcnow)

    patient            = relationship("Patient", back_populates="vitals")
    recorded_by_staff  = relationship("Staff",   back_populates="vitals_recorded")


# ── Diagnosis ─────────────────────────────────────────────────
class Diagnosis(Base):
    __tablename__ = "diagnoses"

    id             = Column(String(20),  primary_key=True)
    patient_id     = Column(String(10),  ForeignKey("patients.id"), nullable=False)
    doctor_id      = Column(String(20),  ForeignKey("staff.id"),    nullable=False)

    diagnosis      = Column(String(300), nullable=False)
    severity       = Column(String(20),  nullable=False)
    clinical_notes = Column(Text,        nullable=True)
    treatment_plan = Column(Text,        nullable=True)
    labs_ordered   = Column(String(300), nullable=True)
    follow_up_date = Column(Date,        nullable=True)
    created_at     = Column(DateTime,    nullable=False, default=datetime.utcnow)

    patient = relationship("Patient", back_populates="diagnoses")
    doctor  = relationship("Staff",   back_populates="diagnoses")


# ── Prescription ──────────────────────────────────────────────
class Prescription(Base):
    __tablename__ = "prescriptions"

    id            = Column(String(20),  primary_key=True)
    patient_id    = Column(String(10),  ForeignKey("patients.id"), nullable=False)
    doctor_id     = Column(String(20),  ForeignKey("staff.id"),    nullable=False)

    medicine      = Column(String(150), nullable=False)
    dosage        = Column(String(50),  nullable=False)
    route         = Column(String(20),  nullable=False, default="Oral")
    frequency     = Column(String(50),  nullable=False)
    duration      = Column(String(50),  nullable=False)
    doctor_note   = Column(Text,        nullable=True)
    prescribed_at = Column(DateTime,    nullable=False, default=datetime.utcnow)

    patient        = relationship("Patient",                  back_populates="prescriptions")
    doctor         = relationship("Staff",                    back_populates="prescriptions")
    administration = relationship("MedicationAdministration", back_populates="prescription",
                                   uselist=False, cascade="all, delete-orphan")

    @property
    def is_given(self) -> bool:
        return self.administration is not None and self.administration.given


# ── Medication Administration ─────────────────────────────────
class MedicationAdministration(Base):
    __tablename__ = "medication_administrations"

    id              = Column(String(20), primary_key=True)
    prescription_id = Column(String(20), ForeignKey("prescriptions.id"), nullable=False, unique=True)
    nurse_id        = Column(String(20), ForeignKey("staff.id"),         nullable=True)

    given      = Column(Boolean,  nullable=False, default=False)
    given_at   = Column(DateTime, nullable=True)
    nurse_note = Column(Text,     nullable=True)

    prescription = relationship("Prescription", back_populates="administration")
    nurse        = relationship("Staff")


# ── Patient Transfer ──────────────────────────────────────────
class PatientTransfer(Base):
    __tablename__ = "patient_transfers"

    id             = Column(String(20),  primary_key=True)
    patient_id     = Column(String(10),  ForeignKey("patients.id"), nullable=False)

    from_ward      = Column(String(60),  nullable=False)
    from_bed       = Column(String(20),  nullable=False)
    to_ward        = Column(String(60),  nullable=False)
    to_bed         = Column(String(20),  nullable=False)
    reason         = Column(String(200), nullable=False)
    notes          = Column(Text,        nullable=True)
    authorised_by  = Column(String(100), nullable=False)
    transferred_at = Column(DateTime,    nullable=False, default=datetime.utcnow)

    patient = relationship("Patient", back_populates="transfers")


# ── Bill ──────────────────────────────────────────────────────
class Bill(Base):
    __tablename__ = "bills"

    id                = Column(String(20),  primary_key=True)
    patient_id        = Column(String(10),  ForeignKey("patients.id"), nullable=False, unique=True)
    status            = Column(String(30),  nullable=False, default="Pending Payment")
    pay_method        = Column(String(30),  nullable=True)
    total_amount      = Column(Float,       nullable=False, default=0.0)
    insurance_covered = Column(Float,       nullable=False, default=0.0)
    net_amount        = Column(Float,       nullable=False, default=0.0)
    generated_at      = Column(DateTime,    nullable=False, default=datetime.utcnow)
    settled_at        = Column(DateTime,    nullable=True)

    patient         = relationship("Patient",        back_populates="bill")
    items           = relationship("BillItem",       back_populates="bill",            cascade="all, delete-orphan")
    insurance_claim = relationship("InsuranceClaim", back_populates="bill", uselist=False, cascade="all, delete-orphan")


class BillItem(Base):
    __tablename__ = "bill_items"

    id      = Column(Integer,     primary_key=True, autoincrement=True)
    bill_id = Column(String(20),  ForeignKey("bills.id"), nullable=False)
    name    = Column(String(150), nullable=False)
    amount  = Column(Float,       nullable=False)

    bill = relationship("Bill", back_populates="items")


class InsuranceClaim(Base):
    __tablename__ = "insurance_claims"

    id               = Column(Integer,    primary_key=True, autoincrement=True)
    bill_id          = Column(String(20), ForeignKey("bills.id"), nullable=False, unique=True)
    provider         = Column(String(30),  nullable=False)
    provider_name    = Column(String(100), nullable=False)
    policy_number    = Column(String(50),  nullable=False)
    holder_name      = Column(String(100), nullable=True)
    coverage_amount  = Column(Float,       nullable=False)
    coverage_pct     = Column(Float,       nullable=False, default=80.0)
    notes            = Column(Text,        nullable=True)
    status           = Column(String(30),  nullable=False, default="Pending Verification")
    submitted_at     = Column(DateTime,    nullable=False, default=datetime.utcnow)
    approved_at      = Column(DateTime,    nullable=True)

    bill = relationship("Bill", back_populates="insurance_claim")


# ── Notification ──────────────────────────────────────────────
class Notification(Base):
    __tablename__ = "notifications"

    id         = Column(String(20),  primary_key=True)
    to_id      = Column(String(20),  nullable=True)
    to_role    = Column(String(20),  nullable=False)
    from_id    = Column(String(20),  nullable=True)
    from_name  = Column(String(100), nullable=False)
    title      = Column(String(200), nullable=False)
    body       = Column(Text,        nullable=False)
    priority   = Column(String(10),  nullable=False, default="Normal")
    is_read    = Column(Boolean,     nullable=False, default=False)
    link_to    = Column(String(100), nullable=True)
    created_at = Column(DateTime,    nullable=False, default=datetime.utcnow)
    patient_id = Column(String(10),  ForeignKey("patients.id"), nullable=True)

    patient = relationship("Patient", back_populates="notifications")


# ── Activity Log ──────────────────────────────────────────────
class ActivityLog(Base):
    __tablename__ = "activity_logs"

    id         = Column(Integer,     primary_key=True, autoincrement=True)
    text       = Column(String(300), nullable=False)
    color      = Column(String(10),  nullable=False, default="#1a56db")
    created_at = Column(DateTime,    nullable=False, default=datetime.utcnow)