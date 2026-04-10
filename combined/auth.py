"""
auth.py — Password hashing, JWT tokens, login logic, file logging
"""

import os
import logging
import logging.handlers
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt as pyjwt
import bcrypt
from sqlalchemy.orm import Session

import models
from exceptions import (
    AuthenticationError,
    AccountPendingError,
    AccountSuspendedError,
    AccountRejectedError,
    DuplicateEmailError,
    InvalidRoleError,
    TokenExpiredError,
)

# ─── Config ───────────────────────────────────────────────────────────────────
SECRET_KEY   = "medicore-login-secret-key-change-in-production"
ALGORITHM    = "HS256"
TOKEN_EXPIRE = 60 * 8


# ─── Password Hashing ─────────────────────────────────────────────────────────
def hash_password(password: str) -> str:
    pw_bytes: bytes = password.encode("utf-8")[:72]
    hashed: bytes   = bcrypt.hashpw(pw_bytes, bcrypt.gensalt())
    return hashed.decode("utf-8")

def verify_password(plain: str, hashed: str) -> bool:
    try:
        pw_bytes: bytes = plain.encode("utf-8")[:72]
        return bcrypt.checkpw(pw_bytes, hashed.encode("utf-8"))
    except Exception:
        return False


# ─── JWT (using PyJWT directly — avoids python-jose issues) ──────────────────
def create_token(user_id: int, role: str, identifier: str) -> str:
    expire  = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_EXPIRE)
    payload = {"sub": str(user_id), "role": role, "identifier": identifier, "exp": expire}
    return pyjwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

def decode_token(token: str) -> dict:
    try:
        return pyjwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except pyjwt.ExpiredSignatureError:
        raise TokenExpiredError()
    except pyjwt.InvalidTokenError:
        raise AuthenticationError("Invalid token")


# ─── File Logger ──────────────────────────────────────────────────────────────
LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
os.makedirs(LOG_DIR, exist_ok=True)

def _build_logger() -> logging.Logger:
    logger = logging.getLogger("medicore.auth")
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    handler = logging.handlers.RotatingFileHandler(
        filename    = os.path.join(LOG_DIR, "login_attempts.log"),
        maxBytes    = 5 * 1024 * 1024,
        backupCount = 5,
        encoding    = "utf-8",
    )
    handler.setFormatter(logging.Formatter(
        fmt     = "%(asctime)s | %(levelname)-8s | %(message)s",
        datefmt = "%Y-%m-%d %H:%M:%S",
    ))
    logger.addHandler(handler)
    return logger

auth_logger: logging.Logger = _build_logger()


# ─── Create Admin ─────────────────────────────────────────────────────────────
def create_admin(db: Session, full_name: str, email: str, password: str) -> models.User:
    exists = db.query(models.User).filter(models.User.email == email.lower()).first()
    if exists:
        raise DuplicateEmailError(email)
    user = models.User(
        full_name       = full_name.strip(),
        email           = email.strip().lower(),
        hashed_password = hash_password(password),
        role            = "admin",
        status          = "approved",
    )
    db.add(user); db.commit(); db.refresh(user)
    auth_logger.info(f"ADMIN CREATED | email={email!r}")
    return user


# ─── Admin creates Staff (Doctor / Pharmacist) ────────────────────────────────
def create_staff(db: Session, full_name: str, email: str,
                 role: str, phone: str = "") -> models.User:
    if role not in {"doctor", "pharmacist"}:
        raise InvalidRoleError(role)
    exists = db.query(models.User).filter(models.User.email == email.lower()).first()
    if exists:
        raise DuplicateEmailError(email)
    user = models.User(
        full_name       = full_name.strip(),
        email           = email.strip().lower(),
        hashed_password = None,
        role            = role,
        status          = "approved",
        phone           = phone.strip() if phone else None,
    )
    db.add(user); db.commit(); db.refresh(user)
    auth_logger.info(f"STAFF CREATED | email={email!r} role={role}")
    return user


# ─── Admin creates Patient ────────────────────────────────────────────────────
def create_patient(db: Session, full_name: str,
                   patient_id: str, phone: str = "",
                   email: str = "") -> models.User:
    pid = patient_id.strip().upper()
    exists = db.query(models.User).filter(models.User.patient_id == pid).first()
    if exists:
        raise DuplicateEmailError(f"Patient ID {pid} already exists")
    if email:
        email_exists = db.query(models.User).filter(models.User.email == email.lower()).first()
        if email_exists:
            raise DuplicateEmailError(email)
    user = models.User(
        full_name  = full_name.strip(),
        patient_id = pid,
        email      = email.strip().lower() if email else None,
        role       = "patient",
        status     = "approved",
        phone      = phone.strip() if phone else None,
    )
    db.add(user); db.commit(); db.refresh(user)
    auth_logger.info(f"PATIENT CREATED | patient_id={pid!r} email={email!r}")
    return user


# ─── Login (email + password) ─────────────────────────────────────────────────
def login_user(db: Session, email: str,
               password: str, ip: str = "unknown") -> models.User:
    user: Optional[models.User] = db.query(models.User).filter(
        models.User.email == email.strip().lower()
    ).first()

    if user is None or user.hashed_password is None:
        auth_logger.warning(f"FAILED | email={email!r} ip={ip}")
        raise AuthenticationError()

    if not verify_password(password, user.hashed_password):
        auth_logger.warning(f"FAILED | email={email!r} ip={ip} → wrong password")
        raise AuthenticationError()

    if user.status == "pending":
        raise AccountPendingError()
    if user.status == "suspended":
        raise AccountSuspendedError()
    if user.status == "rejected":
        raise AccountRejectedError(note=user.rejection_note or "")

    user.last_login = datetime.now(timezone.utc)
    db.commit()
    auth_logger.info(f"SUCCESS | email={email!r} role={user.role} ip={ip}")
    return user  # type: ignore[return-value]