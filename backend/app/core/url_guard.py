from __future__ import annotations

import ipaddress
import socket
from typing import Iterable, Optional
from urllib.parse import urlparse

from fastapi import HTTPException, status

from app.core.config import settings


def _is_blocked_ip(ip_str: str) -> bool:
    ip = ipaddress.ip_address(ip_str)
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_outbound_url(
    url: str,
    block_private: Optional[bool] = None,
    allowed_hosts: Optional[Iterable[str]] = None,
) -> str:
    """Validate outbound HTTP(S) URLs and optionally block private/metadata IPs (SSRF guard)."""
    cleaned = (url or "").strip()
    if not cleaned:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Target URL cannot be empty")

    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in ("http", "https"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported URL scheme '{parsed.scheme}': only http and https are allowed",
        )
    hostname = (parsed.hostname or "").strip().lower()
    if not hostname:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Target URL missing hostname")

    should_block = settings.BLOCK_PRIVATE_NETWORK if block_private is None else block_private
    if not should_block:
        return cleaned

    allowset = {h.strip().lower() for h in (allowed_hosts if allowed_hosts is not None else settings.ALLOWED_OUTBOUND_HOSTS)}
    if hostname in allowset:
        return cleaned

    # Direct IP literal check first
    try:
        if _is_blocked_ip(hostname):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Outbound request to private/internal address '{hostname}' is blocked by SSRF policy",
            )
        return cleaned
    except ValueError:
        pass

    # Resolve DNS and verify all resolved IPs
    try:
        infos = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
    except socket.gaierror as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unable to resolve target hostname '{hostname}'",
        ) from exc

    for info in infos:
        ip_addr = info[4][0]
        if _is_blocked_ip(ip_addr):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Target hostname '{hostname}' resolved to blocked internal IP '{ip_addr}'",
            )

    return cleaned
