"""Hardened ephemeral Docker worker command builder and nftables egress generator."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class HardenedContainerSpec:
    scan_id: str
    step_index: int
    image: str
    network_name: str
    target_host: str
    pinned_ip: str
    allowed_ports: list[int]
    tool_argv: list[str]
    timeout_sec: int = 30
    cpus: str = "0.5"
    memory: str = "256m"
    pids_limit: int = 64


def build_hardened_docker_argv(spec: HardenedContainerSpec) -> list[str]:
    """Build an argv list (never a shell string) for an isolated ephemeral worker container."""
    return [
        "docker",
        "run",
        "--rm",
        "--init",
        f"--name=reconx-{spec.scan_id}-{spec.step_index}",
        "--cap-drop=ALL",
        "--read-only",
        "--security-opt=no-new-privileges:true",
        "--user=65534:65534",
        f"--cpus={spec.cpus}",
        f"--memory={spec.memory}",
        f"--pids-limit={spec.pids_limit}",
        "--tmpfs=/tmp:rw,noexec,nosuid,size=64m",
        f"--network={spec.network_name}",
        "--dns=0.0.0.0",
        f"--add-host={spec.target_host}:{spec.pinned_ip}",
        "--stop-timeout=5",
        spec.image,
        *spec.tool_argv,
    ]


def build_nftables_egress_rules(
    *,
    chain_name: str,
    pinned_ips: list[str],
    allowed_ports: list[int],
) -> str:
    """Generate nftables rules allowing egress ONLY to pinned target IPs & ports."""
    ports_csv = ", ".join(str(p) for p in allowed_ports)
    lines = [
        (
            f"add chain inet filter {chain_name} "
            "{ type filter hook forward priority 0; policy drop; }"
        ),
        f"add rule inet filter {chain_name} ct state established,related accept",
    ]
    for ip in pinned_ips:
        family = "ip6" if ":" in ip else "ip"
        lines.append(
            f"add rule inet filter {chain_name} {family} daddr {ip} "
            f"tcp dport {{ {ports_csv} }} accept"
        )
    lines.append(f"add rule inet filter {chain_name} drop")
    return "\n".join(lines)
