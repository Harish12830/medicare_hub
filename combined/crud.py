from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from fastapi import HTTPException
from datetime import date, timedelta, datetime, timezone
from typing import Optional
import models, schemas


# ─── Prescription CRUD ────────────────────────────────────────────────────────

def get_prescriptions(db: Session):
    return db.query(models.Prescription).order_by(models.Prescription.id.desc()).all()

def create_prescription(db: Session, prescription: schemas.PrescriptionCreate):
    obj = models.Prescription(patient=prescription.patient, medicine=prescription.medicine)
    db.add(obj); db.commit(); db.refresh(obj)
    return obj

def delete_prescription(db: Session, prescription_id: int):
    obj = db.query(models.Prescription).filter(models.Prescription.id == prescription_id).first()
    if not obj: return None
    db.delete(obj); db.commit()
    return obj


# ─── Medicine CRUD ────────────────────────────────────────────────────────────

def get_medicines(db: Session):
    return db.query(models.Medicine).order_by(models.Medicine.id.desc()).all()

def create_medicine(db: Session, medicine: schemas.MedicineCreate):
    existing = db.query(models.Medicine).filter(
        models.Medicine.name.ilike(medicine.name.strip())
    ).first()
    if existing:
        raise HTTPException(400, f'Medicine "{existing.name}" already exists (ID: {existing.id})')
    obj = models.Medicine(
        name=medicine.name.strip(),
        category=medicine.category or "General",
        stock=medicine.stock or 0,
        expiry_date=medicine.expiry_date,
    )
    db.add(obj); db.commit(); db.refresh(obj)
    return obj

def update_medicine(db: Session, medicine_id: int, medicine: schemas.MedicineUpdate):
    obj = db.query(models.Medicine).filter(models.Medicine.id == medicine_id).first()
    if not obj: return None
    if medicine.name        is not None: obj.name        = medicine.name
    if medicine.category    is not None: obj.category    = medicine.category
    if medicine.stock       is not None: obj.stock       = medicine.stock
    if medicine.expiry_date is not None: obj.expiry_date = medicine.expiry_date
    db.commit(); db.refresh(obj)
    return obj

def delete_medicine(db: Session, medicine_id: int):
    obj = db.query(models.Medicine).filter(models.Medicine.id == medicine_id).first()
    if not obj: return None
    db.delete(obj); db.commit()
    return obj

def get_expiring_medicines(db: Session, days: int = 30):
    threshold = date.today() + timedelta(days=days)
    return (db.query(models.Medicine)
        .filter(models.Medicine.expiry_date != None,
                models.Medicine.expiry_date <= threshold)
        .order_by(models.Medicine.expiry_date.asc()).all())