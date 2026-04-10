from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

# ─── Medicine Database ─────────────────────────────────────────────────────────
MEDICINE_URL = "mysql+pymysql://root:@localhost:3308/medicine"

# ─── Auth Database ─────────────────────────────────────────────────────────────
AUTH_URL = "mysql+pymysql://root:@localhost:3308/medicore_auth"

# ── Medicine ───────────────────────────────────────────────────────────────────
med_engine      = create_engine(MEDICINE_URL, pool_pre_ping=True, pool_recycle=3600)
MedSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=med_engine)
MedBase         = declarative_base()

# ── Auth ───────────────────────────────────────────────────────────────────────
auth_engine      = create_engine(AUTH_URL, pool_pre_ping=True, pool_recycle=3600)
AuthSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=auth_engine)
AuthBase         = declarative_base()

# ── Aliases for medicine module (email_alerts, scheduler) ─────────────────────
engine       = med_engine
SessionLocal = MedSessionLocal
Base         = MedBase