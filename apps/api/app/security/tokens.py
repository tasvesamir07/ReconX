"""Cryptographic token generation and SHA-256 digest helpers."""

import hashlib
import hmac
import secrets


def generate_opaque_token(nbytes: int = 32) -> str:
    """Generate a URL-safe high-entropy opaque token."""
    return secrets.token_urlsafe(nbytes)


def sha256_hex(value: str) -> str:
    """Return lowercase SHA-256 hex digest of a UTF-8 string."""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def constant_time_equals(a: str, b: str) -> bool:
    """Compare two strings in constant time."""
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))
