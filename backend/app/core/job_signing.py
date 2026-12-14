"""HMAC signing helpers for worker job envelopes.

The orchestrator writes a JSON config that the scan engine reads. Signing
that envelope lets the engine prove the job was produced by the platform and
was not modified in transit (for example, by another process with access to
the shared work directory).
"""
import hashlib
import hmac
import json
from typing import Any, Mapping, Optional

SIGNATURE_FIELD = "signature"


def canonical_payload(config: Mapping[str, Any]) -> bytes:
    """Deterministic JSON bytes for everything except the signature itself."""
    payload = {k: v for k, v in config.items() if k != SIGNATURE_FIELD}
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    ).encode("utf-8")


def sign_job_config(config: Mapping[str, Any], secret: str) -> dict:
    """Return a copy of ``config`` with a detached HMAC-SHA256 signature."""
    if not secret:
        raise ValueError("A non-empty worker job signing secret is required.")
    signed = dict(config)
    signature = hmac.new(
        secret.encode("utf-8"),
        canonical_payload(signed),
        hashlib.sha256,
    ).hexdigest()
    signed[SIGNATURE_FIELD] = signature
    return signed


def verify_job_config(config: Mapping[str, Any], secret: Optional[str]) -> bool:
    """Constant-time verification of a signed job envelope."""
    if not secret:
        return False
    signature = config.get(SIGNATURE_FIELD)
    if not isinstance(signature, str) or len(signature) != 64:
        return False
    expected = hmac.new(
        secret.encode("utf-8"),
        canonical_payload(config),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(signature, expected)
