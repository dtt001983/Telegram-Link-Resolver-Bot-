from __future__ import annotations

import asyncio
import ipaddress
import os
import socket
from urllib.parse import urljoin, urlsplit, urlunsplit

import httpx

MAX_REDIRECTS = int(os.getenv("MAX_REDIRECTS", "8"))
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT", "12"))
REDIRECT_CODES = {301, 302, 303, 307, 308}


class ResolveError(Exception):
    """A URL could not be safely resolved."""


def _validate_url(url: str) -> str:
    try:
        parts = urlsplit(url.strip())
        if parts.scheme.lower() not in {"http", "https"}:
            raise ResolveError("Chỉ hỗ trợ URL http:// và https://.")
        if not parts.hostname or parts.username or parts.password:
            raise ResolveError("URL không hợp lệ.")
        port = parts.port
        if port not in (None, 80, 443):
            raise ResolveError("Cổng mạng này không được hỗ trợ.")
        host = parts.hostname.rstrip(".").lower()
        if host == "localhost" or host.endswith(".localhost") or host.endswith(".local"):
            raise ResolveError("Từ chối địa chỉ máy cục bộ.")
        # Reject literal IPs unless globally routable.
        try:
            ip = ipaddress.ip_address(host)
            if not ip.is_global:
                raise ResolveError("Từ chối địa chỉ IP riêng hoặc đặc biệt.")
        except ValueError:
            pass
        return urlunsplit((parts.scheme.lower(), parts.netloc, parts.path or "/", parts.query, ""))
    except ValueError as exc:
        raise ResolveError("URL hoặc cổng không hợp lệ.") from exc


async def _check_dns(host: str) -> None:
    try:
        records = await asyncio.to_thread(
            socket.getaddrinfo, host, None, type=socket.SOCK_STREAM
        )
    except socket.gaierror as exc:
        raise ResolveError("Không phân giải được tên miền.") from exc
    addresses = {item[4][0] for item in records}
    if not addresses:
        raise ResolveError("Tên miền không có địa chỉ IP.")
    for address in addresses:
        ip = ipaddress.ip_address(address)
        if not ip.is_global:
            raise ResolveError("Tên miền trỏ tới IP riêng hoặc IP đặc biệt; đã từ chối.")


async def resolve_url(start_url: str) -> tuple[str, int, int]:
    current = _validate_url(start_url)
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(REQUEST_TIMEOUT),
        follow_redirects=False,
        trust_env=False,
        headers={"User-Agent": "LinkNovaBot/0.1 (+https://github.com/)"},
    ) as client:
        for hop in range(MAX_REDIRECTS + 1):
            parts = urlsplit(current)
            await _check_dns(parts.hostname or "")
            try:
                response = await client.get(current)
            except httpx.HTTPError as exc:
                raise ResolveError(f"Lỗi kết nối: {type(exc).__name__}") from exc

            if response.status_code not in REDIRECT_CODES:
                return str(response.url), response.status_code, hop

            location = response.headers.get("location")
            if not location:
                return str(response.url), response.status_code, hop
            current = _validate_url(urljoin(current, location))

    raise ResolveError(f"Vượt quá giới hạn {MAX_REDIRECTS} lần chuyển hướng.")
