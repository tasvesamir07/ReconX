"""Tests for hardened Docker runner, 5 tool adapters, and VM DNS re-validation."""

import json
import socket

import pytest
from worker.adapters import ADAPTER_REGISTRY, get_adapter
from worker.docker_runner import (
    HardenedContainerSpec,
    build_hardened_docker_argv,
    build_nftables_egress_rules,
)
from worker.poller import CLAIM_JOB_SQL, revalidate_claimed_scan


def test_hardened_docker_argv_and_nftables_rules() -> None:
    spec = HardenedContainerSpec(
        scan_id="scan-1",
        step_index=0,
        image="reconx-tools:latest",
        network_name="reconx-net-scan-1",
        target_host="example.com",
        pinned_ip="93.184.216.34",
        allowed_ports=[443],
        tool_argv=["/opt/reconx/bin/tls_inspector", "--url=https://example.com/", "--json"],
    )
    argv = build_hardened_docker_argv(spec)
    assert "--cap-drop=ALL" in argv
    assert "--read-only" in argv
    assert "--security-opt=no-new-privileges:true" in argv
    assert "--dns=0.0.0.0" in argv
    assert "--add-host=example.com:93.184.216.34" in argv

    rules = build_nftables_egress_rules(
        chain_name="scan_1_egress",
        pinned_ips=["93.184.216.34"],
        allowed_ports=[443],
    )
    assert "policy drop" in rules
    assert "ip daddr 93.184.216.34 tcp dport { 443 } accept" in rules


def test_five_adapters_build_argv_and_parse_json() -> None:
    assert set(ADAPTER_REGISTRY.keys()) == {
        "tls_inspector",
        "security_headers",
        "cookie_audit",
        "tech_fingerprint",
        "baseline_probe",
    }
    adapter = get_adapter("tls_inspector")
    argv = adapter.build_argv("https://example.com/")
    assert argv[0] == "/opt/reconx/bin/tls_inspector"

    with pytest.raises(ValueError):
        adapter.build_argv("https://example.com/", extra_args=["--dangerous-flag=1"])

    evidence = adapter.parse_output(
        json.dumps({"summary": "TLS 1.3 active", "findings": [], "metrics": {"tls": "1.3"}})
    )
    assert evidence.tool_name == "tls_inspector"
    assert evidence.raw_metrics["tls"] == "1.3"


def test_vm_poller_sql_and_target_changed_abort() -> None:
    assert "FOR UPDATE SKIP LOCKED" in CLAIM_JOB_SQL

    def _changed_dns(_h, _p, **_kw):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("1.1.1.1", 443))]

    res = revalidate_claimed_scan(
        target_host="example.com",
        target_port=443,
        pinned_ips=["93.184.216.34"],
        domain_revoked=False,
        domain_expired=False,
        resolver=_changed_dns,
    )
    assert res.valid is False
    assert res.status_override == "aborted_target_changed"
