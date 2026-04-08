"""
auth.py — Authentication & Authorization Utilities
====================================================
Simple base64 token auth (no external JWT dependency needed).
Swap with python-jose JWT for production.

Functions:
  make_token(role, uid)   → Bearer token string
  decode_token(token)     → (role, uid) tuple
  get_current_user(creds) → FastAPI dependency → (role, uid)
  require_role(*roles)    → FastAPI dependency factory
"""

from __future__ import annotations

import base64
from typing import Optional, Tuple

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

security = HTTPBearer(auto_error=False)


def make_token(role: str, uid: str) -> str:
    """Encode role:uid as a base64 Bearer token."""
    return base64.b64encode(f"{role}:{uid}".encode()).decode()


def decode_token(token: str) -> Tuple[str, str]:
    """Decode a Bearer token back to (role, uid). Raises 401 on failure."""
    try:
        decoded = base64.b64decode(token.encode()).decode()
        role, uid = decoded.split(":", 1)
        return role, uid
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token. Please log in again.",
        )


def get_current_user(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> Tuple[str, str]:
    """
    FastAPI dependency — extracts and decodes the Bearer token.
    Returns (role, uid) tuple.
    Usage: user = Depends(get_current_user)  then  role, uid = user
    """
    if not creds:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header missing. Use: Authorization: Bearer <token>",
        )
    return decode_token(creds.credentials)


def require_role(*roles: str):
    """
    FastAPI dependency factory — restricts endpoint to specific roles.
    Usage: _ = Depends(require_role("admin", "doctor"))
    Returns (role, uid) if authorised, raises 403 otherwise.

    Example:
        @app.get("/staff")
        def get_staff(_=Depends(require_role("admin"))):
            ...
    """
    def _dependency(user: Tuple[str, str] = Depends(get_current_user)) -> Tuple[str, str]:
        role, uid = user
        if role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required role(s): {list(roles)}. Your role: '{role}'",
            )
        return role, uid
    return _dependency