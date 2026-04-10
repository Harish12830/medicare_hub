"""
create_admin.py — Run this once to create the admin directly in the database.

Usage:
    python create_admin.py

No server needed. Just make sure XAMPP MySQL is running.
"""

import sys
from database import SessionLocal
from auth import hash_password
import models

# ─── Fill in your admin details here ─────────────────────────────────────────
ADMIN_FULL_NAME = "Admin"
ADMIN_ID        = "ADM-001"          # your custom admin ID
ADMIN_EMAIL     = "admin@medicore.com"
ADMIN_PASSWORD  = "Admin@123"        # min 8 chars, 1 uppercase, 1 number
# ─────────────────────────────────────────────────────────────────────────────

def create_admin():
    # Make sure tables exist first
    from database import engine
    models.Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        # Check if admin already exists
        existing = db.query(models.User).filter(
            models.User.role == "admin"
        ).first()

        if existing:
            print(f"⚠️  Admin already exists:")
            print(f"   ID      : {existing.admin_id}")
            print(f"   Email   : {existing.email}")
            print(f"   Created : {existing.created_at}")
            print("\nDelete the existing admin first or use login.")
            return

        # Check admin_id not taken
        id_taken = db.query(models.User).filter(
            models.User.admin_id == ADMIN_ID.upper()
        ).first()
        if id_taken:
            print(f"❌ Admin ID '{ADMIN_ID}' is already taken.")
            return

        # Create admin
        admin = models.User(
            full_name       = ADMIN_FULL_NAME.strip(),
            admin_id        = ADMIN_ID.strip().upper(),
            email           = ADMIN_EMAIL.strip().lower(),
            hashed_password = hash_password(ADMIN_PASSWORD),
            role            = "admin",
            status          = "approved",
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)

        print("=" * 45)
        print("✅ Admin created successfully!")
        print("=" * 45)
        print(f"   Full Name : {admin.full_name}")
        print(f"   Admin ID  : {admin.admin_id}")
        print(f"   Email     : {admin.email}")
        print(f"   Role      : {admin.role}")
        print(f"   Status    : {admin.status}")
        print(f"   DB ID     : {admin.id}")
        print("=" * 45)
        print(f"\nLogin at: http://localhost:8000")
        print(f"Use Admin ID : {admin.admin_id}")
        print(f"Password     : {ADMIN_PASSWORD}")

    except Exception as e:
        db.rollback()
        print(f"❌ Error: {e}")
    finally:
        db.close()


if __name__ == "__main__":
    create_admin()