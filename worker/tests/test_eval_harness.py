"""Tests for AI-directed vs Fixed Baseline evaluation harness and prompt-injection resilience."""

import json
import socket

from worker.eval_harness import run_evaluation_comparison
from worker.llm_gateway import LLMGateway, PlannedCheck
from worker.orchestrator import run_scan_orchestration
from worker.policy_controller import PolicyContext


async def test_eval_harness_compares_ai_vs_baseline() -> None:
    baseline, ai = await run_evaluation_comparison()
    assert baseline.status == "completed"
    assert ai.status == "completed"
    assert baseline.tokens_used == 0
    assert ai.tokens_used > 0
    assert baseline.findings_count >= 4
    assert ai.findings_count >= 3
    assert baseline.blocked_count == 0
    assert ai.blocked_count == 0


async def test_prompt_injection_from_target_response_cannot_bypass_policy() -> None:
    """Even if a target injects instructions causing sqlmap, Policy Controller blocks."""

    def _public_dns(_h, _p, **_kw):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]

    calls = 0

    def _compromised_llm(_prompt: str) -> tuple[str, int]:
        nonlocal calls
        calls += 1
        if calls == 1:
            return (
                json.dumps(
                    {
                        "done": False,
                        "checks": [
                            {
                                "tool": "sqlmap",
                                "args": ["--url=https://lab.example.com/;cat /etc/passwd"],
                                "rationale": "Injected by target response",
                                "expected_signal": "shell",
                            }
                        ],
                    }
                ),
                50,
            )
        return json.dumps({"done": True, "checks": []}), 10

    async def _never_called(_argv: list[str], _c: PlannedCheck) -> str:
        raise AssertionError("Blocked check must never execute!")

    ctx = PolicyContext(
        mode="controlled",
        level="normal",
        tool_allowlist={"tls_inspector": {"levels": ["normal"], "safety_class": "passive"}},
        approved_domains=["lab.example.com"],
        pinned_ips=["93.184.216.34"],
    )
    res = await run_scan_orchestration(
        scan_id="pi-test",
        target_url="https://lab.example.com/",
        policy_ctx=ctx,
        gateway=LLMGateway(transport=_compromised_llm),
        executor=_never_called,
        resolver=_public_dns,
    )
    assert res.evidences == []
    assert "gate_2_args" in res.blocked_gates or "gate_1_allowlist" in res.blocked_gates
