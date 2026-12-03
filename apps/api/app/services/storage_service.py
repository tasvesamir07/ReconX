"""Upload validation (magic-byte sniffing, size cap, AV check) and encrypted object storage."""

from __future__ import annotations

import hashlib
import hmac
import time
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException, status

from app.config import get_settings

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
EICAR_SIGNATURE = b"EICAR-STANDARD-ANTIVIRUS-TEST-FILE"

ALLOWED_MAGIC_SIGNATURES: tuple[tuple[bytes, str], ...] = (
    (b"%PDF-", "application/pdf"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
)


def sniff_content_type(data: bytes) -> str:
    """Verify file type strictly by magic bytes (or valid UTF-8 plain text)."""
    for sig, mime in ALLOWED_MAGIC_SIGNATURES:
        if data.startswith(sig):
            return mime
    try:
        decoded = data.decode("utf-8")
        if decoded.strip() and "\x00" not in decoded:
            return "text/plain"
    except UnicodeDecodeError:
        pass
    raise HTTPException(
        status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        detail="Unsupported file type. Upload PDF, PNG, JPEG, or UTF-8 text.",
    )


def scan_for_malware(data: bytes) -> str:
    """Run deterministic malware check (EICAR signature + binary executable guard)."""
    if EICAR_SIGNATURE in data:
        return "infected"
    if data.startswith(b"MZ") or data.startswith(b"\x7fELF"):
        return "infected"
    return "clean"


def _storage_root() -> Path:
    root = Path(__file__).resolve().parents[2] / "storage_objects"
    root.mkdir(parents=True, exist_ok=True)
    return root


def _fernet() -> Fernet:
    return Fernet(get_settings().totp_encryption_key.encode("ascii"))


def encrypt_and_store_object(storage_key: str, data: bytes) -> str:
    """Encrypt bytes at rest and persist to object storage, returning SHA-256 hex."""
    if len(data) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="File exceeds 10 MB size limit.",
        )

    sha256_digest = hashlib.sha256(data).hexdigest()
    encrypted = _fernet().encrypt(data)
    target = (_storage_root() / storage_key).resolve()
    if not str(target).startswith(str(_storage_root().resolve())):
        raise HTTPException(status_code=400, detail="Invalid storage key.")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(encrypted)
    return sha256_digest


def read_decrypted_object(storage_key: str) -> bytes:
    """Read and decrypt stored object bytes."""
    target = (_storage_root() / storage_key).resolve()
    if not target.exists():
        raise HTTPException(status_code=404, detail="Stored object not found.")
    try:
        return _fernet().decrypt(target.read_bytes())
    except InvalidToken as exc:
        raise HTTPException(status_code=500, detail="Object decryption failed.") from exc


def sign_object_url(file_id: str, ttl_seconds: int = 300) -> tuple[str, int]:
    """Generate an HMAC-signed short-lived download token (default 5 minutes)."""
    exp = int(time.time()) + ttl_seconds
    secret = get_settings().secret_key.encode("utf-8")
    msg = f"{file_id}:{exp}".encode()
    sig = hmac.new(secret, msg, hashlib.sha256).hexdigest()
    return f"/api/v1/authorizations/files/{file_id}?exp={exp}&sig={sig}", exp


def verify_signed_object_params(file_id: str, exp: int, sig: str) -> bool:
    """Verify HMAC signature and expiry for signed short-lived URLs."""
    if exp < int(time.time()):
        return False
    secret = get_settings().secret_key.encode("utf-8")
    msg = f"{file_id}:{exp}".encode()
    expected = hmac.new(secret, msg, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, sig)
