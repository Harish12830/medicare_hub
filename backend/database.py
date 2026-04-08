"""
database.py — MySQL/XAMPP Database Connection for MediCare Hub
"""

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session

from models import Base

# ── XAMPP MySQL Settings ──────────────────────────────────────
DB_HOST     = "localhost"
DB_PORT     = 3306
DB_USER     = "root"
DB_PASSWORD = ""          # Change if you set a password in phpMyAdmin
DB_NAME     = "medicare_hub"

DATABASE_URL = (
    f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}"
    f"@{DB_HOST}:{DB_PORT}/{DB_NAME}?charset=utf8mb4"
)

# ── Engine ────────────────────────────────────────────────────
engine = create_engine(
    DATABASE_URL,
    echo=True,            # prints every SQL statement — set False in production
    pool_pre_ping=True,
    pool_recycle=3600,
)

# ── Session Factory ───────────────────────────────────────────
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# ── FastAPI Dependency ────────────────────────────────────────
def get_db():
    """Yields one DB session per request, always closes after."""
    db: Session = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

# ── Table Creation ────────────────────────────────────────────
def init_db() -> None:
    """
    Creates ALL tables in mysql database if they don't exist.
    Called on app startup. Prints confirmation for each table.
    """
    print("\n=== MediCare Hub: Creating MySQL tables ===")
    try:
        Base.metadata.create_all(bind=engine)
        # Verify by listing tables
        with engine.connect() as conn:
            result = conn.execute(text("SHOW TABLES"))
            tables = [row[0] for row in result]
        print(f"[OK] Tables ready in '{DB_NAME}': {tables}")
        print("===========================================\n")
    except Exception as e:
        print(f"[ERROR] Database error: {e}")
        raise