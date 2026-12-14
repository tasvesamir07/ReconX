"""Tests for plan validation and worker job signing."""
import pytest

from app.core.job_signing import (
    SIGNATURE_FIELD,
    canonical_payload,
    sign_job_config,
    verify_job_config,
)
from app.workers.engine.plan import (
    AIOptionsError,
    build_plan,
    resolve_options,
    validate_ai_options,
)

# ── job signing ───────────────────────────────────────────────────────────

def test_sign_and_verify_round_trip():
    config = {"scan_id": "abc", "target": "https://example.com", "preset": "moderate"}
    signed = sign_job_config(config, "super-secret")
    assert signed[SIGNATURE_FIELD] != config
    assert len(signed[SIGNATURE_FIELD]) == 64
    assert verify_job_config(signed, "super-secret") is True
    # The original mapping is untouched.
    assert SIGNATURE_FIELD not in config


def test_verify_rejects_tampering():
    signed = sign_job_config({"target": "https://example.com"}, "super-secret")
    signed["target"] = "https://evil.example"
    assert verify_job_config(signed, "super-secret") is False


def test_verify_rejects_wrong_or_missing_secret():
    signed = sign_job_config({"target": "https://example.com"}, "super-secret")
    assert verify_job_config(signed, "other-secret") is False
    assert verify_job_config(signed, None) is False
    assert verify_job_config(signed, "") is False


def test_verify_rejects_malformed_signatures():
    assert verify_job_config({"signature": "short"}, "secret") is False
    assert verify_job_config({}, "secret") is False
    assert verify_job_config({"signature": 123}, "secret") is False


def test_sign_requires_secret():
    with pytest.raises(ValueError):
        sign_job_config({"a": 1}, "")


def test_canonical_payload_is_order_independent():
    assert canonical_payload({"a": 1, "b": 2}) == canonical_payload({"b": 2, "a": 1})
    assert SIGNATURE_FIELD.encode() not in canonical_payload({"signature": "x", "a": 1})


# ── plan validation ───────────────────────────────────────────────────────

def test_build_plan_respects_preset_gating():
    normal = {item["check_id"] for item in build_plan("normal")}
    ultimate = {item["check_id"] for item in build_plan("ultimate")}
    assert normal < ultimate
    assert "vuln.cache_poisoning" in ultimate
    assert "vuln.cache_poisoning" not in normal
    # Unknown presets fall back to normal.
    assert build_plan("bogus") == build_plan("normal")


def test_resolve_options_merges_preset_tiers():
    from app.workers.engine.plan import CHECKS

    spec = next(s for s in CHECKS if s.check_id == "network.service_scan")
    moderate = resolve_options(spec, "moderate")
    ultimate = resolve_options(spec, "ultimate")
    assert moderate["top_ports"] == 100
    assert ultimate["top_ports"] == 1000
    # A copy is returned, not the shared dict.
    moderate["top_ports"] = 1
    assert resolve_options(spec, "moderate")["top_ports"] == 100


def test_validate_ai_options_empty_and_base():
    assert validate_ai_options("vuln.sensitive_files", {"depth": "core"}, None) == {"depth": "core"}
    assert validate_ai_options("vuln.sensitive_files", None, {}) == {}


def test_validate_ai_options_accepts_rules():
    merged = validate_ai_options(
        "network.service_scan", {"top_ports": 100}, {"top_ports": 500}
    )
    assert merged["top_ports"] == 500
    assert validate_ai_options("vuln.nuclei", None, {"profile": "ultimate"}) == {
        "profile": "ultimate"
    }
    assert validate_ai_options("fingerprint.technology", None, {"scripts": 0}) == {
        "scripts": 0
    }


@pytest.mark.parametrize(
    "check_id,options",
    [
        ("vuln.sensitive_files", {"unknown": True}),
        ("vuln.sensitive_files", {"depth": "everything"}),
        ("vuln.sensitive_files", {"depth": 3}),
        ("network.service_scan", {"top_ports": 0}),
        ("network.service_scan", {"top_ports": 99999}),
        ("network.service_scan", {"top_ports": True}),
        ("network.service_scan", {"top_ports": "100"}),
        ("network.service_scan", {"timeout": 5}),
        ("vuln.nuclei", {"profile": "aggressive"}),
        ("headers.security_headers", {"anything": 1}),
    ],
)
def test_validate_ai_options_rejects_invalid(check_id, options):
    with pytest.raises(AIOptionsError):
        validate_ai_options(check_id, None, options)


def test_validate_ai_options_rejects_non_object():
    with pytest.raises(AIOptionsError):
        validate_ai_options("vuln.sensitive_files", None, ["depth"])
