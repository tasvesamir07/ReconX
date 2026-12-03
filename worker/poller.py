"""Outbound-only VM job poller using SELECT ... FOR UPDATE SKIP LOCKED."""

from __future__ import annotations

import socket
from collections.abc import Callable
from dataclasses import dataclass

from worker.policy_controller import is_forbidden_ip

CLAIM_JOB_SQL = """
WITH next_job AS (
    SELECT jq.id, jq.scan_id
    FROM jobs_queue jq
    WHERE jq.status = 'queued'
    ORDER BY jq.created_at ASC
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE jobs_queue jq
SET status = 'claimed',
    claimed_by = :worker_id,
    claimed_at = now(),
    heartbeat_at = now()
FROM next_job
WHERE jq.id = next_job.id
RETURNING jq.id, jq.scan_id;
"""


@dataclass(frozen=True)
class ClaimValidationResult:
    valid: bool
    reason: str | None = None
    status_override: str | None = None


def revalidate_claimed_scan(
    *,
    target_host: str,
    target_port: int,
    pinned_ips: list[str],
    domain_revoked: bool,
    domain_expired: bool,
    resolver: Callable | None = None,
) -> ClaimValidationResult:
    """Re-validate authorization and re-resolve DNS when the VM claims the job."""
    if domain_revoked:
        return ClaimValidationResult(
            valid=False,
            reason="Authorization revoked before execution.",
            status_override="cancelled",
        )
    if domain_expired:
        return ClaimValidationResult(
            valid=False,
            reason="Authorization expired before execution.",
            status_override="cancelled",
        )

    addr_fn = resolver or socket.getaddrinfo
    try:
        infos = addr_fn(target_host, target_port, type=socket.SOCK_STREAM)
    except OSError:
        return ClaimValidationResult(
            valid=False,
            reason="DNS resolution failed on VM claim.",
            status_override="failed",
        )

    current_ips: set[str] = set()
    for info in infos:
        sockaddr = info[4]
        if not sockaddr:
            continue
        ip_str = str(sockaddr[0])
        if is_forbidden_ip(ip_str):
            return ClaimValidationResult(
                valid=False,
                reason="target_changed: resolved to forbidden IP.",
                status_override="aborted_target_changed",
            )
        current_ips.add(ip_str)

    if not current_ips or current_ips != set(pinned_ips):
        return ClaimValidationResult(
            valid=False,
            reason="target_changed: DNS IP set changed since scan intake.",
            status_override="aborted_target_changed",
        )

    return ClaimValidationResult(valid=True)
