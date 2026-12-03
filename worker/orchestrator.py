"""Parallel scan orchestrator with Policy Controller, budgets, redaction, and cancellation."""

from __future__ import annotations

import asyncio
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from worker.adapters import get_adapter
from worker.adapters.core import AdapterEvidence
from worker.llm_gateway import LLMGateway, PlannedCheck
from worker.policy_controller import CheckRequest, PolicyContext, evaluate_policy_gates

SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)(authorization:\s*bearer\s+)[A-Za-z0-9._-]+"),
    re.compile(r"(?i)(api[_-]?key\s*[=:]\s*)[A-Za-z0-9._-]+"),
    re.compile(r"(?i)(set-cookie:\s*[^=]+=)[^;\s]+"),
)


def redact_log_line(line: str) -> str:
    """Redact sensitive tokens and cookie values before emitting step.output events."""
    redacted = line
    for pattern in SECRET_PATTERNS:
        redacted = pattern.sub(r"\1[REDACTED]", redacted)
    return redacted


@dataclass
class OrchestratorResult:
    status: str
    tokens_used: int
    events: list[dict[str, Any]] = field(default_factory=list)
    evidences: list[AdapterEvidence] = field(default_factory=list)
    blocked_gates: list[str] = field(default_factory=list)


async def run_scan_orchestration(
    *,
    scan_id: str,
    target_url: str,
    policy_ctx: PolicyContext,
    gateway: LLMGateway,
    executor: Callable[[list[str], PlannedCheck], Awaitable[str]],
    is_cancelled: Callable[[], bool] | None = None,
    resolver: Callable | None = None,
) -> OrchestratorResult:
    """Run the Agent -> Policy Controller -> Parallel Worker loop with replayable events."""
    events: list[dict[str, Any]] = []
    evidences: list[AdapterEvidence] = []
    blocked_gates: list[str] = []
    completed_tools: set[str] = set()
    summaries: list[str] = []
    tokens_used = 0
    step_counter = 0

    def emit(event_type: str, payload: dict[str, Any]) -> None:
        events.append({"scan_id": scan_id, "event_type": event_type, "payload": payload})

    emit("scan.stage", {"stage": "running"})
    semaphore = asyncio.Semaphore(max(1, policy_ctx.max_parallel))

    for _round in range(5):
        if is_cancelled and is_cancelled():
            emit("scan.finished", {"status": "cancelled", "reason": "Cancelled by operator"})
            return OrchestratorResult(
                status="cancelled",
                tokens_used=tokens_used,
                events=events,
                evidences=evidences,
                blocked_gates=blocked_gates,
            )

        remaining_tokens = max(0, policy_ctx.remaining_tokens - tokens_used)
        decision, spent, used_fallback = gateway.plan_next_steps(
            target_url=target_url,
            level=policy_ctx.level,
            completed_tools=completed_tools,
            prior_evidence_summaries=summaries,
            remaining_tokens=remaining_tokens,
        )
        tokens_used += spent
        emit(
            "budget.tick",
            {
                "tokens_used": tokens_used,
                "remaining_tokens": max(0, policy_ctx.remaining_tokens - tokens_used),
                "remaining_time_sec": policy_ctx.remaining_time_sec,
            },
        )
        emit(
            "agent.decision",
            {
                "used_fallback": used_fallback,
                "done": decision.done,
                "planned_tools": [c.tool for c in decision.checks],
            },
        )

        if decision.done or not decision.checks:
            break

        async def _run_one(check: PlannedCheck, idx: int, rem_tokens: int) -> None:
            nonlocal step_counter
            try:
                adapter = get_adapter(check.tool)
                argv = adapter.build_argv(target_url, check.args)
                safety_class = adapter.safety_class
            except (KeyError, ValueError) as exc:
                argv = [check.tool, *check.args]
                safety_class = "passive"
                emit(
                    "policy.denied",
                    {
                        "step_index": idx,
                        "tool": check.tool,
                        "gate": "gate_2_args",
                        "reason": str(exc),
                        "rationale": check.rationale,
                    },
                )
                blocked_gates.append("gate_2_args")
                completed_tools.add(check.tool)
                return

            gate_res = evaluate_policy_gates(
                CheckRequest(
                    tool=check.tool,
                    argv=argv,
                    target_url=target_url,
                    safety_class=safety_class,
                    estimated_tokens=50,
                ),
                policy_ctx.model_copy(
                    update={"remaining_tokens": rem_tokens}
                ),
                resolver=resolver,
            )
            if not gate_res.allowed:
                gate_name = gate_res.failed_gate or "policy_denied"
                blocked_gates.append(gate_name)
                emit(
                    "policy.denied",
                    {
                        "step_index": idx,
                        "tool": check.tool,
                        "gate": gate_name,
                        "reason": gate_res.reason,
                        "rationale": check.rationale,
                    },
                )
                completed_tools.add(check.tool)
                return

            async with semaphore:
                emit(
                    "step.started",
                    {
                        "step_index": idx,
                        "tool": check.tool,
                        "rationale": check.rationale,
                        "expected_signal": check.expected_signal,
                    },
                )
                stdout = await executor(argv, check)
                emit(
                    "step.output",
                    {
                        "step_index": idx,
                        "tool": check.tool,
                        "line": redact_log_line(stdout[:300]),
                    },
                )
                evidence = adapter.parse_output(stdout)
                evidences.append(evidence)
                summaries.append(evidence.summary)
                completed_tools.add(check.tool)
                emit(
                    "step.finished",
                    {
                        "step_index": idx,
                        "tool": check.tool,
                        "status": "succeeded",
                        "summary": evidence.summary,
                    },
                )

        tasks = []
        round_rem_tokens = max(0, policy_ctx.remaining_tokens - tokens_used)
        for check in decision.checks:
            tasks.append(_run_one(check, step_counter, round_rem_tokens))
            step_counter += 1
        await asyncio.gather(*tasks)

    final_status = "partial" if blocked_gates and not evidences else "completed"
    emit("scan.finished", {"status": final_status, "evidence_count": len(evidences)})
    return OrchestratorResult(
        status=final_status,
        tokens_used=tokens_used,
        events=events,
        evidences=evidences,
        blocked_gates=blocked_gates,
    )
