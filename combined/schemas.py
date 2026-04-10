from pydantic import BaseModel, field_validator
from datetime import datetime, date
from typing import Optional


# ─── Prescription Schemas ─────────────────────────────────────────────────────

class PrescriptionCreate(BaseModel):
    patient: str
    medicine: str

    @field_validator('patient', 'medicine')
    @classmethod
    def not_empty(cls, v, info):
        if not v or not v.strip():
            raise ValueError(f'{info.field_name} cannot be empty')
        return v.strip()


class PrescriptionOut(BaseModel):
    id: int
    patient: str
    medicine: str
    created_at: Optional[datetime] = None
    class Config:
        from_attributes = True


# ─── Medicine Schemas ─────────────────────────────────────────────────────────

class MedicineCreate(BaseModel):
    name: str
    category: Optional[str] = "General"
    stock: Optional[int] = 0
    expiry_date: Optional[date] = None

    @field_validator('name')
    @classmethod
    def name_valid(cls, v):
        if not v or not v.strip(): raise ValueError('Medicine name is required')
        if len(v.strip()) < 2:     raise ValueError('Medicine name must be at least 2 characters')
        return v.strip()

    @field_validator('stock')
    @classmethod
    def stock_valid(cls, v):
        if v is None: return 0
        if v < 0: raise ValueError('Stock cannot be negative')
        return v

    @field_validator('category')
    @classmethod
    def category_valid(cls, v):
        return (v or 'General').strip()


class MedicineUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    stock: Optional[int] = None
    expiry_date: Optional[date] = None


class MedicineOut(BaseModel):
    id: int
    name: str
    category: str
    stock: int
    expiry_date: Optional[date] = None
    created_at: Optional[datetime] = None
    class Config:
        from_attributes = True


# ─── Auth Schemas ─────────────────────────────────────────────────────────────

class CreateStaffUser(BaseModel):
    full_name : str
    email     : str
    role      : str
    phone     : Optional[str] = None

    @field_validator("full_name")
    @classmethod
    def name_valid(cls, v):
        if not v or not v.strip(): raise ValueError("Full name is required")
        return v.strip()

    @field_validator("email")
    @classmethod
    def email_valid(cls, v):
        v = v.strip().lower()
        if "@" not in v or "." not in v.split("@")[-1]: raise ValueError("Invalid email address")
        return v

    @field_validator("role")
    @classmethod
    def role_valid(cls, v):
        if v not in {"doctor", "pharmacist"}: raise ValueError("Role must be doctor or pharmacist")
        return v


class CreatePatient(BaseModel):
    full_name  : str
    patient_id : str
    email      : Optional[str] = None   # optional — allows email login
    phone      : Optional[str] = None

    @field_validator("full_name")
    @classmethod
    def name_valid(cls, v):
        if not v or not v.strip(): raise ValueError("Full name is required")
        return v.strip()

    @field_validator("patient_id")
    @classmethod
    def pid_valid(cls, v):
        if not v or not v.strip(): raise ValueError("Patient ID is required")
        return v.strip().upper()

    @field_validator("email")
    @classmethod
    def email_valid(cls, v):
        if v is None: return v
        v = v.strip().lower()
        if "@" not in v or "." not in v.split("@")[-1]: raise ValueError("Invalid email address")
        return v


class AdminRegister(BaseModel):
    full_name : str
    email     : str
    password  : str

    @field_validator("full_name")
    @classmethod
    def name_valid(cls, v): return v.strip()

    @field_validator("email")
    @classmethod
    def email_valid(cls, v):
        v = v.strip().lower()
        if "@" not in v or "." not in v.split("@")[-1]: raise ValueError("Invalid email")
        return v

    @field_validator("password")
    @classmethod
    def password_valid(cls, v):
        if len(v) < 8:                      raise ValueError("Password must be at least 8 characters")
        if not any(c.isupper() for c in v): raise ValueError("Must contain at least one uppercase letter")
        if not any(c.isdigit() for c in v): raise ValueError("Must contain at least one number")
        return v


class StaffLogin(BaseModel):
    email    : str
    password : str

    @field_validator("email")
    @classmethod
    def email_lower(cls, v): return v.strip().lower()


class UserOut(BaseModel):
    id               : int
    full_name        : str
    email            : Optional[str]  = None
    patient_id       : Optional[str]  = None
    role             : str
    status           : str
    phone            : Optional[str]       = None
    cert_doc_path    : Optional[str]       = None
    cert_expiry_date : Optional[date]      = None
    cert_status      : Optional[str]       = "not_uploaded"
    created_at       : Optional[datetime]  = None
    last_login       : Optional[datetime]  = None
    class Config:
        from_attributes = True


class LoginResponse(BaseModel):
    token   : str
    user    : UserOut
    message : str


class RejectUser(BaseModel):
    rejection_note : Optional[str] = "Does not meet requirements"


# ─── OTP Schemas ──────────────────────────────────────────────────────────────

class OTPRequest(BaseModel):
    email      : Optional[str] = None
    patient_id : Optional[str] = None
    role       : str

class OTPVerify(BaseModel):
    email      : Optional[str] = None
    patient_id : Optional[str] = None
    otp_code   : str
    role       : str

class OTPResponse(BaseModel):
    success : bool
    message : str
    method  : Optional[str]     = None
    otp     : Optional[str]     = None
    name    : Optional[str]     = None
    token   : Optional[str]     = None
    user    : Optional[UserOut] = None