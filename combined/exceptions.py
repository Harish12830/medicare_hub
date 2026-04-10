"""
Custom Exception Classes — Login Module
Python concept: Exception hierarchy using class inheritance
"""


# ─── Base ─────────────────────────────────────────────────────────────────────

class MediCoreError(Exception):
    """Base exception for all login module errors."""
    def __init__(self, message: str, code: str = "ERROR"):
        self.message = message
        self.code    = code
        super().__init__(self.message)


# ─── Auth Exceptions ──────────────────────────────────────────────────────────

class AuthenticationError(MediCoreError):
    def __init__(self, message: str = "Invalid email or password"):
        super().__init__(message, code="AUTH_FAILED")

class AccountPendingError(MediCoreError):
    def __init__(self):
        super().__init__("Your account is pending admin approval", code="PENDING")

class AccountSuspendedError(MediCoreError):
    def __init__(self):
        super().__init__("Your account has been suspended", code="SUSPENDED")

class AccountRejectedError(MediCoreError):
    def __init__(self, note: str = ""):
        self.note = note
        super().__init__("Your registration was rejected", code="REJECTED")

class TokenExpiredError(MediCoreError):
    def __init__(self):
        super().__init__("Session expired. Please log in again.", code="TOKEN_EXPIRED")


# ─── Registration Exceptions ──────────────────────────────────────────────────

class DuplicateEmailError(MediCoreError):
    def __init__(self, email: str):
        super().__init__(f"Email '{email}' is already registered", code="DUPLICATE_EMAIL")

class WeakPasswordError(MediCoreError):
    def __init__(self, reason: str):
        super().__init__(reason, code="WEAK_PASSWORD")

class InvalidRoleError(MediCoreError):
    def __init__(self, role: str):
        super().__init__(
            f"'{role}' is not valid. Choose: doctor, patient, pharmacist",
            code="INVALID_ROLE"
        )