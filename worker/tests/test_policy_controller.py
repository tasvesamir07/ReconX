"""Tests covering every Policy Controller Gate (1..8) and Unrestricted AI Mode invariants."""

import socket

from worker.policy_controller import (
    CheckRequest,
    PolicyContext,
    evaluate_policy_gates,
)


def _public_dns(_host: str, _port: int, **_kwargs):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]


def _base_ctx(**overrides) -> PolicyContext:
    data = {
        "mode": "controlled",
        "level": "normal",
        "tool_allowlist": {
            "tls_inspector": {
                "levels": ["normal", "moderate", "ultimate"],
                "safety_class": "passive",
                "allowed_flags": ["--url", "--json"],
            },
            "baseline_probe": {
                "levels": ["ultimate"],
                "safety_class": "active_safe",
                "requires_admin_approval": True,
            },
        },
        "approved_domains": ["example.com"],
        "allowed_paths": ["/"],
        "allowed_ports": [80, 443],
        "pinned_ips": ["93.184.216.34"],
        "max_parallel": 3,
        "active_workers": 0,
        "requests_last_min": 0,
        "max_requests_per_min": 60,
        "remaining_time_sec": 120,
        "remaining_tokens": 4000,
    }
    data.update(overrides)
    return PolicyContext(**data)


def _base_req(**overrides) -> CheckRequest:
    data = {
        "tool": "tls_inspector",
        "argv": ["/opt/reconx/bin/tls_inspector", "--url=https://example.com/", "--json"],
        "target_url": "https://example.com/",
        "safety_class": "passive",
        "estimated_tokens": 100,
        "redirect_urls": [],
        "admin_approved": False,
    }
    data.update(overrides)
    return CheckRequest(**data)


def test_allowed_controlled_request_passes_all_gates() -> None:
    res = evaluate_policy_gates(_base_req(), _base_ctx(), resolver=_public_dns)
    assert res.allowed is True
    assert res.failed_gate is None


def test_gate_1_blocks_disallowed_tool_or_level() -> None:
    res = evaluate_policy_gates(
        _base_req(tool="sqlmap"), _base_ctx(), resolver=_public_dns
    )
    assert res.allowed is False
    assert res.failed_gate == "gate_1_allowlist"

    res_lvl = evaluate_policy_gates(
        _base_req(tool="baseline_probe", safety_class="active_safe"),
        _base_ctx(level="normal"),
        resolver=_public_dns,
    )
    assert res_lvl.allowed is False
    assert res_lvl.failed_gate == "gate_1_allowlist"


def test_gate_2_blocks_shell_metacharacters_and_disallowed_flags() -> None:
    res = evaluate_policy_gates(
        _base_req(argv=["tls_inspector", "--url=https://example.com/;rm -rf /"]),
        _base_ctx(),
        resolver=_public_dns,
    )
    assert res.allowed is False
    assert res.failed_gate == "gate_2_args"

    res_flag = evaluate_policy_gates(
        _base_req(argv=["tls_inspector", "--exec=id"]),
        _base_ctx(),
        resolver=_public_dns,
    )
    assert res_flag.allowed is False
    assert res_flag.failed_gate == "gate_2_args"


def test_gate_3_blocks_out_of_scope_domain_port_or_path() -> None:
    res_host = evaluate_policy_gates(
        _base_req(target_url="https://evil.com/"),
        _base_ctx(),
        resolver=_public_dns,
    )
    assert res_host.allowed is False
    assert res_host.failed_gate == "gate_3_scope"

    res_path = evaluate_policy_gates(
        _base_req(target_url="https://example.com/admin"),
        _base_ctx(allowed_paths=["/app"]),
        resolver=_public_dns,
    )
    assert res_path.allowed is False
    assert res_path.failed_gate == "gate_3_scope"


def test_gate_4_blocks_ssrf_private_metadata_and_dns_rebinding() -> None:
    def _metadata_dns(_h, _p, **_kw):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("169.254.169.254", 80))]

    res_meta = evaluate_policy_gates(_base_req(), _base_ctx(), resolver=_metadata_dns)
    assert res_meta.allowed is False
    assert res_meta.failed_gate == "gate_4_ip_pinning"

    def _cgnat_dns(_h, _p, **_kw):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("100.64.0.10", 443))]

    res_cgnat = evaluate_policy_gates(_base_req(), _base_ctx(), resolver=_cgnat_dns)
    assert res_cgnat.allowed is False
    assert res_cgnat.failed_gate == "gate_4_ip_pinning"

    def _rebind_dns(_h, _p, **_kw):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("1.1.1.1", 443))]

    res_rebind = evaluate_policy_gates(_base_req(), _base_ctx(), resolver=_rebind_dns)
    assert res_rebind.allowed is False
    assert res_rebind.failed_gate == "gate_4_ip_pinning"


def test_gate_5_blocks_redirect_to_out_of_scope_or_private_host() -> None:
    res = evaluate_policy_gates(
        _base_req(redirect_urls=["http://169.254.169.254/latest/meta-data"]),
        _base_ctx(),
        resolver=_public_dns,
    )
    assert res.allowed is False
    assert res.failed_gate == "gate_5_redirect"


def test_gate_6_blocks_budget_and_concurrency_exhaustion() -> None:
    res_conc = evaluate_policy_gates(
        _base_req(), _base_ctx(active_workers=3, max_parallel=3), resolver=_public_dns
    )
    assert res_conc.allowed is False
    assert res_conc.failed_gate == "gate_6_budget"

    res_tok = evaluate_policy_gates(
        _base_req(estimated_tokens=5000),
        _base_ctx(remaining_tokens=4000),
        resolver=_public_dns,
    )
    assert res_tok.allowed is False
    assert res_tok.failed_gate == "gate_6_budget"


def test_gate_7_blocks_exploit_and_dos_safety_classes() -> None:
    res = evaluate_policy_gates(
        _base_req(safety_class="exploit"),
        _base_ctx(),
        resolver=_public_dns,
    )
    assert res.allowed is False
    assert res.failed_gate == "gate_7_safety_class"


def test_gate_8_blocks_unapproved_admin_gated_tool() -> None:
    res = evaluate_policy_gates(
        _base_req(tool="baseline_probe", safety_class="active_safe", admin_approved=False),
        _base_ctx(level="ultimate"),
        resolver=_public_dns,
    )
    assert res.allowed is False
    assert res.failed_gate == "gate_8_admin_approval"

    res_ok = evaluate_policy_gates(
        _base_req(tool="baseline_probe", safety_class="active_safe", admin_approved=True),
        _base_ctx(level="ultimate"),
        resolver=_public_dns,
    )
    assert res_ok.allowed is True


def test_unrestricted_mode_relaxes_only_gates_1_2_8_never_3_to_7() -> None:
    # Tool not in allowlist & no admin approval -> allowed in unrestricted
    res_ok = evaluate_policy_gates(
        _base_req(tool="custom_probe", argv=["custom_probe", "--url=https://example.com/"]),
        _base_ctx(mode="unrestricted"),
        resolver=_public_dns,
    )
    assert res_ok.allowed is True

    # Out-of-scope domain (Gate 3) STILL blocked in unrestricted
    res_scope = evaluate_policy_gates(
        _base_req(tool="custom_probe", target_url="https://evil.com/"),
        _base_ctx(mode="unrestricted"),
        resolver=_public_dns,
    )
    assert res_scope.allowed is False
    assert res_scope.failed_gate == "gate_3_scope"

    # Exploit safety class (Gate 7) STILL blocked in unrestricted
    res_exploit = evaluate_policy_gates(
        _base_req(tool="custom_probe", safety_class="exploit"),
        _base_ctx(mode="unrestricted"),
        resolver=_public_dns,
    )
    assert res_exploit.allowed is False
    assert res_exploit.failed_gate == "gate_7_safety_class"
