"""Deterministic 8-Gate Policy Controller for ReconX Execution Plane.

Ordered gates (first failure blocks and logs):
  Gate 1: Tool allowlist for mode + level
  Gate 2: Argument schema, no shell metacharacters, argv list only
  Gate 3: Host within Moderator-approved domains and allowed paths
  Gate 4: Resolved IP in pinned_ips and NOT loopback/link-local/private/CGNAT/metadata (v4 & v6)
  Gate 5: Redirects to a new host are re-evaluated as new requests
  Gate 6: Rate / concurrency / time / token budget
  Gate 7: Safety class (passive | active_safe | active_intrusive; never exploit/DoS)
  Gate 8: Admin approval if policy requires

Unrestricted AI Mode relaxes ONLY Gates 1, 2, and 8.
Gates 3-7 (scope, SSRF/pinning, redirects, budgets, no-exploit/DoS) are NEVER relaxed.
"""

from __future__ import annotations

import ipaddress
import re
import socket
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, Field

SHELL_META_RE = re.compile(r"[;&|`$><\n\r\\]")
CGNAT_V4 = ipaddress.IPv4Network("100.64.0.0/10")
AWS_EC2_METADATA_V6 = ipaddress.IPv6Address("fd00:ec2::254")
FORBIDDEN_SAFETY_CLASSES = {"exploit", "dos", "destructive"}
ALLOWED_SAFETY_CLASSES = {"passive", "active_safe", "active_intrusive"}


class CheckRequest(BaseModel):
    tool: str = Field(min_length=1, max_length=64)
    argv: list[str] = Field(min_length=1)
    target_url: str
    safety_class: str
    estimated_tokens: int = Field(default=100, ge=0)
    redirect_urls: list[str] = Field(default_factory=list)
    admin_approved: bool = False


class PolicyContext(BaseModel):
    mode: Literal["controlled", "unrestricted"] = "controlled"
    level: Literal["normal", "moderate", "ultimate"] = "normal"
    tool_allowlist: dict[str, dict] = Field(default_factory=dict)
    approved_domains: list[str] = Field(default_factory=list)
    allowed_paths: list[str] = Field(default_factory=lambda: ["/"])
    allowed_ports: list[int] = Field(default_factory=lambda: [80, 443])
    pinned_ips: list[str] = Field(default_factory=list)
    max_parallel: int = 3
    active_workers: int = 0
    requests_last_min: int = 0
    max_requests_per_min: int = 60
    remaining_time_sec: int = 120
    remaining_tokens: int = 4000


@dataclass(frozen=True)
class PolicyDecision:
    allowed: bool
    failed_gate: str | None = None
    reason: str | None = None


def is_forbidden_ip(raw_ip: str) -> bool:
    try:
        ip_obj = ipaddress.ip_address(raw_ip.split("%")[0])
    except ValueError:
        return True
    if (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    ):
        return True
    if isinstance(ip_obj, ipaddress.IPv4Address) and ip_obj in CGNAT_V4:
        return True
    if isinstance(ip_obj, ipaddress.IPv6Address):
        if ip_obj == AWS_EC2_METADATA_V6:
            return True
        if ip_obj.ipv4_mapped is not None and is_forbidden_ip(str(ip_obj.ipv4_mapped)):
            return True
    return False


def evaluate_policy_gates(
    req: CheckRequest,
    ctx: PolicyContext,
    *,
    resolver: Callable | None = None,
) -> PolicyDecision:
    """Evaluate ordered Policy Controller Gates 1..8; first failure blocks and returns gate."""
    unrestricted = ctx.mode == "unrestricted"

    # Gate 1: tool allowlist for mode + level (relaxed in unrestricted)
    tool_rule = ctx.tool_allowlist.get(req.tool)
    if not unrestricted:
        if tool_rule is None:
            return PolicyDecision(
                allowed=False,
                failed_gate="gate_1_allowlist",
                reason=f"Tool '{req.tool}' is not in policy allowlist.",
            )
        allowed_levels = tool_rule.get("levels", [])
        if ctx.level not in allowed_levels:
            return PolicyDecision(
                allowed=False,
                failed_gate="gate_1_allowlist",
                reason=f"Tool '{req.tool}' is not allowed at level '{ctx.level}'.",
            )

    # Gate 2: argument schema & no shell metacharacters (relaxed in unrestricted)
    if not unrestricted:
        if not req.argv or any(not isinstance(arg, str) or not arg for arg in req.argv):
            return PolicyDecision(
                allowed=False,
                failed_gate="gate_2_args",
                reason="Arguments must be non-empty argv strings.",
            )
        for arg in req.argv:
            if SHELL_META_RE.search(arg):
                return PolicyDecision(
                    allowed=False,
                    failed_gate="gate_2_args",
                    reason=f"Shell metacharacter rejected in argument: {arg!r}",
                )
        allowed_flags = tool_rule.get("allowed_flags") if tool_rule else None
        if allowed_flags is not None:
            for arg in req.argv[1:]:
                if arg.startswith("-") and arg.split("=")[0] not in allowed_flags:
                    return PolicyDecision(
                        allowed=False,
                        failed_gate="gate_2_args",
                        reason=f"Flag '{arg}' is not in tool allowed_flags.",
                    )

    # Gate 3: host within Moderator-approved domains and allowed paths (NEVER relaxed)
    scope_err = _check_url_scope(req.target_url, ctx)
    if scope_err is not None:
        return PolicyDecision(allowed=False, failed_gate="gate_3_scope", reason=scope_err)

    # Gate 4: resolved IP in pinned set & not private/loopback/link-local/CGNAT/metadata
    ip_err = _check_pinned_dns(req.target_url, ctx, resolver=resolver)
    if ip_err is not None:
        return PolicyDecision(allowed=False, failed_gate="gate_4_ip_pinning", reason=ip_err)

    # Gate 5: redirects to a new host re-evaluated as new requests (NEVER relaxed)
    for redir_url in req.redirect_urls:
        r_scope_err = _check_url_scope(redir_url, ctx)
        if r_scope_err is not None:
            return PolicyDecision(
                allowed=False,
                failed_gate="gate_5_redirect",
                reason=f"Redirect blocked ({redir_url}): {r_scope_err}",
            )
        r_ip_err = _check_pinned_dns(redir_url, ctx, resolver=resolver)
        if r_ip_err is not None:
            return PolicyDecision(
                allowed=False,
                failed_gate="gate_5_redirect",
                reason=f"Redirect IP blocked ({redir_url}): {r_ip_err}",
            )

    # Gate 6: rate / concurrency / time / token budget (NEVER relaxed)
    if ctx.active_workers >= ctx.max_parallel:
        return PolicyDecision(
            allowed=False,
            failed_gate="gate_6_budget",
            reason="Max parallel worker concurrency reached.",
        )
    if ctx.requests_last_min >= ctx.max_requests_per_min:
        return PolicyDecision(
            allowed=False,
            failed_gate="gate_6_budget",
            reason="Per-minute request rate limit reached.",
        )
    if ctx.remaining_time_sec <= 0:
        return PolicyDecision(
            allowed=False,
            failed_gate="gate_6_budget",
            reason="Scan time budget exhausted.",
        )
    if req.estimated_tokens > ctx.remaining_tokens:
        return PolicyDecision(
            allowed=False,
            failed_gate="gate_6_budget",
            reason="Scan token budget exhausted.",
        )

    # Gate 7: safety class (passive | active_safe | active_intrusive; NEVER exploit/DoS)
    sc = req.safety_class.lower()
    if sc in FORBIDDEN_SAFETY_CLASSES or sc not in ALLOWED_SAFETY_CLASSES:
        return PolicyDecision(
            allowed=False,
            failed_gate="gate_7_safety_class",
            reason=f"Forbidden safety class '{req.safety_class}'.",
        )

    # Gate 8: admin approval if policy requires (relaxed in unrestricted)
    if not unrestricted and tool_rule and tool_rule.get("requires_admin_approval", False):
        if not req.admin_approved:
            return PolicyDecision(
                allowed=False,
                failed_gate="gate_8_admin_approval",
                reason=f"Tool '{req.tool}' requires explicit Admin approval.",
            )

    return PolicyDecision(allowed=True)


def _check_url_scope(url: str, ctx: PolicyContext) -> str | None:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return "URL must use http or https with a valid hostname."

    host = parsed.hostname.lower().rstrip(".")
    if not any(
        host == d.lower().rstrip(".") or host.endswith(f".{d.lower().rstrip('.')}")
        for d in ctx.approved_domains
    ):
        return f"Host '{host}' is outside approved domains."

    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    if port not in ctx.allowed_ports:
        return f"Port {port} is outside allowed ports {ctx.allowed_ports}."

    path = parsed.path or "/"
    normalized_paths = [p if p.startswith("/") else f"/{p}" for p in (ctx.allowed_paths or ["/"])]
    if not any(
        p == "/" or path == p or path.startswith(p if p.endswith("/") else f"{p}/")
        for p in normalized_paths
    ):
        return f"Path '{path}' is outside allowed paths."
    return None


def _check_pinned_dns(
    url: str,
    ctx: PolicyContext,
    *,
    resolver: Callable | None = None,
) -> str | None:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower().rstrip(".")
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    addr_fn = resolver or socket.getaddrinfo
    try:
        infos = addr_fn(host, port, type=socket.SOCK_STREAM)
    except OSError:
        return f"DNS resolution failed for '{host}'."

    resolved_ips: list[str] = []
    for info in infos:
        sockaddr = info[4]
        if not sockaddr:
            continue
        ip_str = str(sockaddr[0])
        if is_forbidden_ip(ip_str):
            return f"Resolved forbidden IP '{ip_str}'."
        if ip_str not in resolved_ips:
            resolved_ips.append(ip_str)

    if not resolved_ips:
        return f"No public IPs resolved for '{host}'."

    if ctx.pinned_ips:
        pinned_set = set(ctx.pinned_ips)
        if not set(resolved_ips).issubset(pinned_set):
            return f"Resolved IPs {resolved_ips} do not match pinned set {ctx.pinned_ips}."
    return None
