"""
setup_db.py — MediCare Hub Database Setup & Seeder
====================================================
Run this ONCE before starting the FastAPI server.

Steps:
  1. Connects to MySQL via XAMPP (localhost:3306)
  2. Creates the 'medicare_hub' database if it doesn't exist
  3. Creates all 13 tables from models.py
  4. Seeds default staff (5 members) and beds (11 beds)

Usage:
  pip install pymysql sqlalchemy
  python setup_db.py

Then start your server:
  uvicorn main:app --reload --port 8000
"""

from __future__ import annotations

from datetime import datetime

import pymysql
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# ── Import your models ────────────────────────────────────────
from models import Base, Staff, Bed

# ── XAMPP MySQL Settings ──────────────────────────────────────
DB_HOST     = "localhost"
DB_PORT     = 3306
DB_USER     = "root"
DB_PASSWORD = ""           # Change if you set a password in phpMyAdmin
DB_NAME     = "medicare_hub"


# ─────────────────────────────────────────────────────────────
# STEP 1 — Create the database (if it doesn't exist)
# ─────────────────────────────────────────────────────────────
def create_database() -> None:
    print(f"\n[1/3] Connecting to MySQL at {DB_HOST}:{DB_PORT} ...")
    conn = pymysql.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        charset="utf8mb4",
    )
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS `{DB_NAME}` "
                f"CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
            )
            conn.commit()
        print(f"  ✓ Database '{DB_NAME}' is ready.")
    finally:
        conn.close()


# ─────────────────────────────────────────────────────────────
# STEP 2 — Create all tables via SQLAlchemy models
# ─────────────────────────────────────────────────────────────
def create_tables(engine) -> None:
    print("\n[2/3] Creating tables from models.py ...")
    Base.metadata.create_all(bind=engine)

    # Verify
    with engine.connect() as conn:
        result = conn.execute(text("SHOW TABLES"))
        tables = [row[0] for row in result]
    print(f"  ✓ Tables created: {tables}")


# ─────────────────────────────────────────────────────────────
# STEP 3 — Seed default data
# ─────────────────────────────────────────────────────────────
DEFAULT_STAFF = [
    {"id": "DR001", "name": "Dr. Priya Nair",   "role": "Doctor", "dept": "Cardiology",       "status": "On Duty"},
    {"id": "DR002", "name": "Dr. Arjun Raj",    "role": "Doctor", "dept": "Neurology",        "status": "On Duty"},
    {"id": "DR003", "name": "Dr. Meena Suresh", "role": "Doctor", "dept": "General Medicine", "status": "On Duty"},
    {"id": "NR001", "name": "Nurse Kavitha R",  "role": "Nurse",  "dept": "ICU Ward",         "status": "On Duty"},
    {"id": "NR002", "name": "Nurse Rani S",     "role": "Nurse",  "dept": "General Ward",     "status": "On Duty"},
]

DEFAULT_BEDS = [
    {"ward": "ICU",          "num": "ICU-01", "status": "free"},
    {"ward": "ICU",          "num": "ICU-02", "status": "free"},
    {"ward": "ICU",          "num": "ICU-03", "status": "free"},
    {"ward": "General Ward", "num": "GW-01",  "status": "free"},
    {"ward": "General Ward", "num": "GW-02",  "status": "free"},
    {"ward": "General Ward", "num": "GW-03",  "status": "free"},
    {"ward": "General Ward", "num": "GW-04",  "status": "free"},
    {"ward": "Neurology",    "num": "NEU-01", "status": "free"},
    {"ward": "Neurology",    "num": "NEU-02", "status": "free"},
    {"ward": "Cardiology",   "num": "CAR-01", "status": "free"},
    {"ward": "Cardiology",   "num": "CAR-02", "status": "free"},
]


def seed_data(session) -> None:
    print("\n[3/3] Seeding default data ...")

    # Seed staff (skip if already exists)
    staff_added = 0
    for s in DEFAULT_STAFF:
        exists = session.get(Staff, s["id"])
        if not exists:
            session.add(Staff(
                id=s["id"],
                name=s["name"],
                role=s["role"],
                dept=s["dept"],
                status=s["status"],
                created_at=datetime.utcnow(),
            ))
            staff_added += 1

    # Seed beds (skip if num already exists)
    beds_added = 0
    for b in DEFAULT_BEDS:
        exists = session.query(Bed).filter(Bed.num == b["num"]).first()
        if not exists:
            session.add(Bed(
                ward=b["ward"],
                num=b["num"],
                status=b["status"],
                created_at=datetime.utcnow(),
            ))
            beds_added += 1

    session.commit()
    print(f"  ✓ Staff seeded: {staff_added} added (skipped existing)")
    print(f"  ✓ Beds seeded:  {beds_added} added (skipped existing)")


# ─────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────
def main():
    print("=" * 50)
    print("  MediCare Hub — Database Setup")
    print("=" * 50)

    # Step 1: Create DB
    create_database()

    # Step 2: Create tables
    DATABASE_URL = (
        f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}"
        f"@{DB_HOST}:{DB_PORT}/{DB_NAME}?charset=utf8mb4"
    )
    engine = create_engine(DATABASE_URL, echo=False, pool_pre_ping=True)
    create_tables(engine)

    # Step 3: Seed data
    Session = sessionmaker(bind=engine)
    session = Session()
    try:
        seed_data(session)
    finally:
        session.close()

    print("\n" + "=" * 50)
    print("  ✅ Setup complete!")
    print("  Now run:  uvicorn main:app --reload --port 8000")
    print("  Docs at:  http://localhost:8000/docs")
    print("=" * 50 + "\n")


if __name__ == "__main__":
    main()