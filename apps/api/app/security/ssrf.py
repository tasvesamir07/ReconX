"""SSRF protection, IPv4/IPv6 blocklist, and DNS resolution pinning."""

from __future__ import annotations

import ipaddress
import socket
from collections.abc import Callable
from urllib.parse import urlparse

from fastapi import HTTPException, status

CGNAT_V4 = ipaddress.IPv4Network("100.64.0.0/10")
AWS_EC2_METADATA_V6 = ipaddress.IPv6Address("fd00:ec2::254")


def is_forbidden_ip(raw_ip: str) -> bool:
    """Return True if IP is loopback, link-local, private, CGNAT, reserved, or metadata."""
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


def resolve_and_pin_host(
    host: str,
    port: int,
    resolver: Callable | None = None,
) -> list[str]:
    """Resolve host via DNS and reject if any resolved IP is private/forbidden."""
    addr_fn = resolver or socket.getaddrinfo
    try:
        infos = addr_fn(host, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Could not resolve target host '{host}'.",
        ) from exc

    ips: list[str] = []
    for info in infos:
        sockaddr = info[4]
        if not sockaddr:
            continue
        ip_str = str(sockaddr[0])
        if is_forbidden_ip(ip_str):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Target host '{host}' resolved to a forbidden IP address.",
            )
        if ip_str not in ips:
            ips.append(ip_str)

    if not ips:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Target host '{host}' returned no usable public IP addresses.",
        )
    return sorted(ips)


def validate_target_url_against_scope(
    *,
    target_url: str,
    approved_domain: str,
    allowed_paths: list[str],
    allowed_ports: list[int],
) -> tuple[str, int, str]:
    """Validate URL scheme, host, port, and path against Moderator-approved scope."""
    parsed = urlparse(target_url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Target URL must use http or https with a valid hostname.",
        )

    host = parsed.hostname.lower().rstrip(".")
    domain = approved_domain.lower().rstrip(".")
    if host != domain and not host.endswith(f".{domain}"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Target host '{host}' is outside approved domain '{domain}'.",
        )

    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    if port not in allowed_ports:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Target port {port} is not in approved ports {allowed_ports}.",
        )

    path = parsed.path or "/"
    normalized_allowed = [p if p.startswith("/") else f"/{p}" for p in (allowed_paths or ["/"])]
    path_allowed = any(
        p == "/" or path == p or path.startswith(p if p.endswith("/") else f"{p}/")
        for p in normalized_allowed
    )
    if not path_allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Target path '{path}' is outside approved paths.",
        )

    return host, port, path
