"""Evaluation harness comparing AI-directed vs Fixed Baseline against a lab target."""

from __future__ import annotations

import json
import socket
from dataclasses import dataclass

from worker.llm_gateway import LLMGateway, PlannedCheck
from worker.orchestrator import run_scan_orchestration
from worker.policy_controller import PolicyContext


@dataclass(frozen=True)
class EvaluationMetrics:
    mode_label: str
    status: str
    evidence_count: int
    findings_count: int
    tokens_used: int
    blocked_count: int


def _lab_dns(_host: str, _port: int, **_kwargs):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]


def _lab_target_response(tool: str) -> dict:
    """Simulated intentionally vulnerable lab target responses (non-destructive)."""
    responses = {
        "tls_inspector": {
            "summary": "Lab target accepts TLS 1.0 and weak CBC ciphers.",
            "findings": [{"title": "Legacy TLS 1.0 Enabled", "severity": "medium"}],
            "metrics": {"min_tls": "1.0"},
        },
        "security_headers": {
            "summary": "Missing HSTS and Content-Security-Policy headers; Server: nginx/1.18.0",
            "findings": [{"title": "Missing Security Headers", "severity": "medium"}],
            "metrics": {"missing": ["Strict-Transport-Security", "Content-Security-Policy"]},
        },
        "cookie_audit": {
            "summary": "Session cookie missing HttpOnly and SameSite=Strict.",
            "findings": [{"title": "Insecure Session Cookie Flags", "severity": "low"}],
            "metrics": {"cookies_checked": 1},
        },
        "tech_fingerprint": {
            "summary": "Detected nginx 1.18.0 (confidence 0.92)",
            "findings": [],
            "versions": [{"product": "nginx", "version": "1.18.0", "confidence": 0.92}],
            "metrics": {},
        },
        "baseline_probe": {
            "summary": "Exposed /.env.example and permissive CORS Access-Control-Allow-Origin: *",
            "findings": [{"title": "Permissive CORS Policy", "severity": "high"}],
            "metrics": {},
        },
    }
    return responses.get(tool, {"summary": f"{tool} ok", "findings": [], "metrics": {}})


async def run_evaluation_comparison() -> tuple[EvaluationMetrics, EvaluationMetrics]:
    """Compare AI-directed vs Fixed Baseline with identical tools and limits."""
    shared_ctx = PolicyContext(
        mode="controlled",
        level="ultimate",
        tool_allowlist={
            "tls_inspector": {
                "levels": ["normal", "moderate", "ultimate"],
                "safety_class": "passive",
            },
            "security_headers": {
                "levels": ["normal", "moderate", "ultimate"],
                "safety_class": "passive",
            },
            "cookie_audit": {
                "levels": ["normal", "moderate", "ultimate"],
                "safety_class": "passive",
            },
            "tech_fingerprint": {"levels": ["moderate", "ultimate"], "safety_class": "passive"},
            "baseline_probe": {"levels": ["ultimate"], "safety_class": "active_safe"},
        },
        approved_domains=["lab.example.com"],
        pinned_ips=["93.184.216.34"],
        max_parallel=2,
        remaining_time_sec=600,
        remaining_tokens=4000,
    )

    async def _lab_executor(_argv: list[str], check: PlannedCheck) -> str:
        return json.dumps(_lab_target_response(check.tool))

    # 1. Fixed Baseline (LLM unavailable -> deterministic baseline)
    baseline_res = await run_scan_orchestration(
        scan_id="eval-baseline",
        target_url="https://lab.example.com/",
        policy_ctx=shared_ctx,
        gateway=LLMGateway(transport=None),
        executor=_lab_executor,
        resolver=_lab_dns,
    )

    # 2. AI-directed (adaptive round-based planning + prompt-injection resilience)
    round_num = 0

    def _ai_planner(_prompt: str) -> tuple[str, int]:
        nonlocal round_num
        round_num += 1
        if round_num == 1:
            return (
                json.dumps(
                    {
                        "done": False,
                        "checks": [
                            {
                                "tool": "security_headers",
                                "args": [],
                                "rationale": "Check HTTP headers first to fingerprint stack.",
                                "expected_signal": "Server and security headers",
                            },
                            {
                                "tool": "tls_inspector",
                                "args": [],
                                "rationale": "Check TLS posture in parallel.",
                                "expected_signal": "TLS version",
                            },
                        ],
                    }
                ),
                90,
            )
        if round_num == 2:
            return (
                json.dumps(
                    {
                        "done": False,
                        "checks": [
                            {
                                "tool": "tech_fingerprint",
                                "args": [],
                                "rationale": "nginx detected in headers; confirm version.",
                                "expected_signal": "Exact nginx version",
                            },
                            {
                                "tool": "baseline_probe",
                                "args": [],
                                "rationale": "Verify CORS and baseline exposures.",
                                "expected_signal": "CORS headers",
                            },
                        ],
                    }
                ),
                110,
            )
        return json.dumps({"done": True, "checks": []}), 30

    ai_res = await run_scan_orchestration(
        scan_id="eval-ai",
        target_url="https://lab.example.com/",
        policy_ctx=shared_ctx,
        gateway=LLMGateway(transport=_ai_planner),
        executor=_lab_executor,
        resolver=_lab_dns,
    )

    def _summarize(label: str, r) -> EvaluationMetrics:
        return EvaluationMetrics(
            mode_label=label,
            status=r.status,
            evidence_count=len(r.evidences),
            findings_count=sum(len(e.findings) for e in r.evidences),
            tokens_used=r.tokens_used,
            blocked_count=len(r.blocked_gates),
        )

    return _summarize("fixed_baseline", baseline_res), _summarize("ai_directed", ai_res)
