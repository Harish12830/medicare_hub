from sqlalchemy import Column, Integer, String, DateTime, Enum, Text, Date
from sqlalchemy.sql import func
from database import MedBase, AuthBase


# ─── Medicine Tables (medicine DB) ───────────────────────────────────────────

class Prescription(MedBase):
    __tablename__ = "prescriptions"
    id         = Column(Integer, primary_key=True, index=True, autoincrement=True)
    patient    = Column(String(255), nullable=False)
    medicine   = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Medicine(MedBase):
    __tablename__ = "medicines"
    id          = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name        = Column(String(255), nullable=False, unique=True)
    category    = Column(String(100), nullable=False, default="General")
    stock       = Column(Integer, nullable=False, default=0)
    expiry_date = Column(DateTime, nullable=True, default=None)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())


# ─── Auth Tables (medicore_auth DB) ──────────────────────────────────────────

class User(AuthBase):
    __tablename__ = "users"
    id               = Column(Integer,     primary_key=True, index=True, autoincrement=True)
    full_name        = Column(String(255), nullable=False)
    email            = Column(String(255), nullable=True,  unique=True, index=True)
    hashed_password  = Column(String(255), nullable=True)
    patient_id       = Column(String(50),  nullable=True,  unique=True, index=True)
    admin_id         = Column(String(50),  nullable=True,  unique=True, index=True)
    role             = Column(Enum("admin", "doctor", "patient", "pharmacist"), nullable=False)
    status           = Column(Enum("pending", "approved", "rejected", "suspended"), nullable=False, default="approved")
    phone            = Column(String(20),  nullable=True)
    license_doc_path = Column(String(512), nullable=True)
    cert_doc_path    = Column(String(512), nullable=True)
    cert_expiry_date = Column(Date,        nullable=True)
    cert_status      = Column(Enum("valid","expiring_soon","expired","not_uploaded"), nullable=False, default="not_uploaded")
    approved_by      = Column(Integer,     nullable=True)
    approved_at      = Column(DateTime(timezone=True), nullable=True)
    rejection_note   = Column(Text,        nullable=True)
    last_login       = Column(DateTime(timezone=True), nullable=True)
    created_at       = Column(DateTime(timezone=True), server_default=func.now())


class OTP(AuthBase):
    __tablename__ = "otps"
    id         = Column(Integer,  primary_key=True, index=True, autoincrement=True)
    user_id    = Column(Integer,  nullable=False, index=True)
    otp_code   = Column(String(6),  nullable=False)
    purpose    = Column(String(50), nullable=False, default="login")
    used       = Column(Integer,    nullable=False, default=0)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())