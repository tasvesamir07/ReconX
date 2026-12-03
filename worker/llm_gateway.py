"""LLM Gateway with strict JSON-schema routing, token budgets, and fixed-baseline fallback."""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from typing import Any

from pydantic import BaseModel, Field, ValidationError


class PlannedCheck(BaseModel):
    tool: str = Field(min_length=1, max_length=64)
    args: list[str] = Field(default_factory=list)
    rationale: str = Field(min_length=3, max_length=500)
    expected_signal: str = Field(min_length=3, max_length=300)


class AgentDecisionSchema(BaseModel):
    checks: list[PlannedCheck] = Field(default_factory=list)
    done: bool = False


FIXED_BASELINE_PLAN: tuple[PlannedCheck, ...] = (
    PlannedCheck(
        tool="tls_inspector",
        args=[],
        rationale="Inspect TLS versions, cipher suites, and certificate validity.",
        expected_signal="TLS handshake metadata and certificate expiry",
    ),
    PlannedCheck(
        tool="security_headers",
        args=[],
        rationale="Evaluate HSTS, CSP, X-Frame-Options, and content-type headers.",
        expected_signal="HTTP security response header presence",
    ),
    PlannedCheck(
        tool="cookie_audit",
        args=[],
        rationale="Check session and preference cookies for HttpOnly, Secure, and SameSite.",
        expected_signal="Set-Cookie attribute posture",
    ),
    PlannedCheck(
        tool="tech_fingerprint",
        args=[],
        rationale="Fingerprint server banners and framework headers conservatively.",
        expected_signal="Technology and version candidates with confidence",
    ),
    PlannedCheck(
        tool="baseline_probe",
        args=[],
        rationale="Run non-destructive baseline path checks (robots.txt, security.txt, CORS).",
        expected_signal="Baseline exposure signals without state mutation",
    ),
)


def wrap_untrusted_target_data(raw_text: str) -> str:
    """Delimit target-originated data so prompt injection cannot mix into instructions."""
    sanitized = raw_text.replace("<<<END_UNTRUSTED_TARGET_DATA>>>", "[REDACTED_MARKER]")
    return f"<<<UNTRUSTED_TARGET_DATA>>>\n{sanitized}\n<<<END_UNTRUSTED_TARGET_DATA>>>"


class LLMGateway:
    """Rate-limited, retrying LLM gateway with automatic fixed-baseline fallback."""

    def __init__(
        self,
        *,
        transport: Callable[[str], tuple[str, int]] | None = None,
        max_retries: int = 2,
        min_interval_sec: float = 0.0,
    ) -> None:
        self._transport = transport
        self._max_retries = max_retries
        self._min_interval_sec = min_interval_sec
        self._last_call_ts = 0.0

    def plan_next_steps(
        self,
        *,
        target_url: str,
        level: str,
        completed_tools: set[str],
        prior_evidence_summaries: list[str],
        remaining_tokens: int,
    ) -> tuple[AgentDecisionSchema, int, bool]:
        """Return (decision, tokens_spent, used_fallback)."""
        if self._transport is None or remaining_tokens < 150:
            return self._fallback_plan(level=level, completed_tools=completed_tools), 0, True

        delimited_evidence = "\n".join(
            wrap_untrusted_target_data(s) for s in prior_evidence_summaries[-6:]
        )
        prompt = (
            f"Target: {target_url}\n"
            f"Level: {level}\n"
            f"Completed: {sorted(completed_tools)}\n"
            f"Evidence:\n{delimited_evidence}"
        )

        for _ in range(self._max_retries + 1):
            elapsed = time.monotonic() - self._last_call_ts
            if elapsed < self._min_interval_sec:
                time.sleep(self._min_interval_sec - elapsed)
            self._last_call_ts = time.monotonic()

            try:
                raw_json, tokens_used = self._transport(prompt)
                parsed: Any = json.loads(raw_json)
                decision = AgentDecisionSchema.model_validate(parsed)
                return decision, max(0, int(tokens_used)), False
            except (ValueError, ValidationError, RuntimeError):
                continue

        return self._fallback_plan(level=level, completed_tools=completed_tools), 0, True

    @staticmethod
    def _fallback_plan(*, level: str, completed_tools: set[str]) -> AgentDecisionSchema:
        allowed_by_level = {
            "normal": {"tls_inspector", "security_headers", "cookie_audit"},
            "moderate": {
                "tls_inspector",
                "security_headers",
                "cookie_audit",
                "tech_fingerprint",
            },
            "ultimate": {
                "tls_inspector",
                "security_headers",
                "cookie_audit",
                "tech_fingerprint",
                "baseline_probe",
            },
        }.get(level, {"tls_inspector", "security_headers", "cookie_audit"})

        remaining = [
            check
            for check in FIXED_BASELINE_PLAN
            if check.tool in allowed_by_level and check.tool not in completed_tools
        ]
        if not remaining:
            return AgentDecisionSchema(checks=[], done=True)
        return AgentDecisionSchema(checks=remaining, done=False)
