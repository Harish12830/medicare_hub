"""
cert_service.py — Doctor certificate upload, storage and expiry validation
"""

import os, uuid, logging
from datetime import date, timedelta
from typing import Optional
from fastapi import UploadFile, HTTPException
from sqlalchemy.orm import Session
import models

logger = logging.getLogger("medicore.cert")

CERT_DIR         = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads", "certificates")
ALLOWED_EXTS     = {".pdf", ".jpg", ".jpeg", ".png"}
ALLOWED_TYPES    = {"application/pdf", "image/jpeg", "image/png", "image/jpg"}
MAX_SIZE_MB      = 5
EXPIRY_WARN_DAYS = 30

os.makedirs(CERT_DIR, exist_ok=True)


def save_certificate(file: UploadFile, doctor_id: int) -> str:
    ext = os.path.splitext(file.filename or "cert")[1].lower()
    if ext not in ALLOWED_EXTS:
        raise HTTPException(400, f"Invalid file type '{ext}'. Allowed: PDF, JPG, PNG")
    content = file.file.read()
    if len(content) / (1024 * 1024) > MAX_SIZE_MB:
        raise HTTPException(400, f"File too large. Max {MAX_SIZE_MB}MB allowed.")
    filename = f"doctor_{doctor_id}_{uuid.uuid4().hex[:8]}{ext}"
    filepath = os.path.join(CERT_DIR, filename)
    with open(filepath, "wb") as f:
        f.write(content)
    return filepath


def compute_cert_status(expiry_date: Optional[date]) -> str:
    if expiry_date is None:
        return "not_uploaded"
    today = date.today()
    if expiry_date < today:
        return "expired"
    if expiry_date <= today + timedelta(days=EXPIRY_WARN_DAYS):
        return "expiring_soon"
    return "valid"


def refresh_all_cert_statuses(db: Session) -> int:
    doctors = db.query(models.User).filter(models.User.role == "doctor").all()
    count = 0
    for doc in doctors:
        new_status = compute_cert_status(doc.cert_expiry_date)
        if doc.cert_status != new_status:
            doc.cert_status = new_status
            count += 1
    db.commit()
    return count


def get_cert_summary(db: Session) -> dict:
    doctors = db.query(models.User).filter(models.User.role == "doctor").all()
    summary = {"valid": 0, "expiring_soon": 0, "expired": 0, "not_uploaded": 0, "total": len(doctors)}
    for d in doctors:
        status = compute_cert_status(d.cert_expiry_date)
        summary[status] = summary.get(status, 0) + 1
    return summary