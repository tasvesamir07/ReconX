"""First 5 deterministic tool adapters with declared flags, argv builders, and parsers."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, Field


class AdapterEvidence(BaseModel):
    tool_name: str
    summary: str
    findings: list[dict[str, Any]] = Field(default_factory=list)
    versions: list[dict[str, Any]] = Field(default_factory=list)
    raw_metrics: dict[str, Any] = Field(default_factory=dict)


@dataclass(frozen=True)
class ToolAdapter:
    name: str
    safety_class: Literal["passive", "active_safe", "active_intrusive"]
    allowed_flags: tuple[str, ...]
    image: str = "reconx-tools:latest"

    def build_argv(self, target_url: str, extra_args: list[str] | None = None) -> list[str]:
        """Build an argv list (never a shell string) validating every flag."""
        args = [f"--url={target_url}", "--json"]
        if extra_args:
            for arg in extra_args:
                flag = arg.split("=")[0]
                if flag not in self.allowed_flags:
                    raise ValueError(f"Disallowed flag '{flag}' for adapter '{self.name}'.")
                args.append(arg)
        return [f"/opt/reconx/bin/{self.name}", *args]

    def parse_output(self, stdout: str) -> AdapterEvidence:
        """Deterministically parse JSON stdout into validated AdapterEvidence."""
        data = json.loads(stdout)
        return AdapterEvidence(
            tool_name=self.name,
            summary=str(data.get("summary", f"{self.name} completed")),
            findings=list(data.get("findings", [])),
            versions=list(data.get("versions", [])),
            raw_metrics=dict(data.get("metrics", {})),
        )


ADAPTER_REGISTRY: dict[str, ToolAdapter] = {
    "tls_inspector": ToolAdapter(
        name="tls_inspector",
        safety_class="passive",
        allowed_flags=("--url", "--json", "--min-tls"),
    ),
    "security_headers": ToolAdapter(
        name="security_headers",
        safety_class="passive",
        allowed_flags=("--url", "--json", "--follow-same-host"),
    ),
    "cookie_audit": ToolAdapter(
        name="cookie_audit",
        safety_class="passive",
        allowed_flags=("--url", "--json"),
    ),
    "tech_fingerprint": ToolAdapter(
        name="tech_fingerprint",
        safety_class="passive",
        allowed_flags=("--url", "--json", "--min-confidence"),
    ),
    "baseline_probe": ToolAdapter(
        name="baseline_probe",
        safety_class="active_safe",
        allowed_flags=("--url", "--json", "--max-paths"),
    ),
}


def get_adapter(tool_name: str) -> ToolAdapter:
    if tool_name not in ADAPTER_REGISTRY:
        raise KeyError(f"Unknown tool adapter '{tool_name}'.")
    return ADAPTER_REGISTRY[tool_name]
