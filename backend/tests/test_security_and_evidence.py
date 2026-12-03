"""Unit and integration tests for security controls, rate limiting, headers, and evidence integrity."""
import hashlib
import json

import pytest

from app.core.exceptions import ReconXException
from app.core.rate_limit import SlidingWindowLimiter
from app.workers.engine.checks import redact


def test_sliding_window_rate_limiter_enforces_limit(monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", True)
    limiter = SlidingWindowLimiter()

    limiter.check("client-1", limit=2, window_seconds=60.0)
    limiter.check("client-1", limit=2, window_seconds=60.0)

    with pytest.raises(ReconXException) as exc_info:
        limiter.check("client-1", limit=2, window_seconds=60.0)

    assert exc_info.value.status_code == 429
    assert exc_info.value.detail["code"] == "RATE_LIMITED"
    assert exc_info.value.detail["details"]["retry_after"] >= 1


def test_security_headers_present_on_health_endpoint(client):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("Referrer-Policy") is not None
    assert res.headers.get("X-Frame-Options") == "DENY"
    assert res.headers.get("Content-Security-Policy") is not None


def test_redact_masks_secrets_and_hash_is_deterministic():
    raw = "PASSWORD=super_secret_token_12345\nAWS_SECRET_ACCESS_KEY=AKIAIOSFODNN7EXAMPLE"
    redacted = redact(raw)
    assert "super_secret_token_12345" not in redacted

    payload = {"host": "example.com", "status": 200, "tls": "TLSv1.3"}
    canonical_a = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    canonical_b = json.dumps(
        {"tls": "TLSv1.3", "status": 200, "host": "example.com"},
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    assert hashlib.sha256(canonical_a).hexdigest() == hashlib.sha256(canonical_b).hexdigest()


def test_production_config_guardrails_reject_unsafe_defaults():
    from app.config import Settings

    unsafe_secret = Settings(
        APP_ENV="production",
        APP_SECRET_KEY="reconx-dev-secret-key-minimum-32-chars-long!",
        SEED_DEMO_DATA=False,
        SESSION_COOKIE_SECURE=True,
    )
    with pytest.raises(RuntimeError, match="APP_SECRET_KEY"):
        unsafe_secret.validate_production_config()

    unsafe_seed = Settings(
        APP_ENV="production",
        APP_SECRET_KEY="x" * 40,
        SEED_DEMO_DATA=True,
        SESSION_COOKIE_SECURE=True,
    )
    with pytest.raises(RuntimeError, match="SEED_DEMO_DATA"):
        unsafe_seed.validate_production_config()

    unsafe_cookie = Settings(
        APP_ENV="production",
        APP_SECRET_KEY="x" * 40,
        SEED_DEMO_DATA=False,
        SESSION_COOKIE_SECURE=False,
    )
    with pytest.raises(RuntimeError, match="SESSION_COOKIE_SECURE"):
        unsafe_cookie.validate_production_config()

    safe_prod = Settings(
        APP_ENV="production",
        APP_SECRET_KEY="x" * 40,
        SEED_DEMO_DATA=False,
        SESSION_COOKIE_SECURE=True,
        ALLOWED_HOSTS="api.reconx.example",
    )
    assert safe_prod.validate_production_config() == []
