"""TOTP multi-factor authentication helpers (enforced for Admin and Moderator)."""

import pyotp
from cryptography.fernet import Fernet, InvalidToken

from app.config import get_settings


def _fernet() -> Fernet:
    key = get_settings().totp_encryption_key.encode("ascii")
    return Fernet(key)


def generate_totp_secret() -> str:
    """Generate a new base32 TOTP secret."""
    return pyotp.random_base32()


def encrypt_totp_secret(secret: str) -> str:
    """Encrypt a base32 TOTP secret for database storage."""
    return _fernet().encrypt(secret.encode("utf-8")).decode("ascii")


def decrypt_totp_secret(encrypted_secret: str) -> str | None:
    """Decrypt a stored TOTP secret, returning None if decryption fails."""
    try:
        return _fernet().decrypt(encrypted_secret.encode("ascii")).decode("utf-8")
    except InvalidToken:
        return None


def build_provisioning_uri(secret: str, email: str, issuer: str = "ReconX") -> str:
    """Return otpauth:// provisioning URI for authenticator apps."""
    return pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name=issuer)


def verify_totp_code(secret: str, code: str) -> bool:
    """Verify a 6-digit TOTP code allowing +-1 time step skew."""
    normalized = code.strip().replace(" ", "")
    if not normalized.isdigit() or len(normalized) != 6:
        return False
    return pyotp.TOTP(secret).verify(normalized, valid_window=1)
