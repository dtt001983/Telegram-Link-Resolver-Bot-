from __future__ import annotations

import asyncio
import html
import ipaddress
import os
import re
import socket
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlunsplit

import httpx

MAX_REDIRECTS = int(os.getenv("MAX_REDIRECTS", "8"))
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT", "12"))
REDIRECT_CODES = {301, 302, 303, 307, 308}
MAX_HTML_BYTES = int(os.getenv("MAX_HTML_BYTES", str(2 * 1024 * 1024)))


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


class _MetaRefreshParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.target: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "meta" or self.target:
            return
        values = {key.lower(): (value or "") for key, value in attrs}
        if values.get("http-equiv", "").strip().lower() != "refresh":
            return
        match = re.search(r"(?:^|;)\\s*url\\s*=\\s*['\\"]?(.+?)['\\"]?\\s*$",
                          values.get("content", ""), re.IGNORECASE)
        if match:
            self.target = html.unescape(match.group(1).strip().strip("'\\""))


_JS_REDIRECT_PATTERNS = (
    re.compile(r"""(?:window\\s*\\.\\s*)?location(?:\\s*\\.\\s*href)?\\s*=\\s*(['"])(.*?)\\1""", re.I | re.S),
    re.compile(r"""(?:window\\s*\\.\\s*)?location\\s*\\.\\s*(?:assign|replace)\\s*\\(\\s*(['"])(.*?)\\1\\s*\\)""", re.I | re.S),
)


def extract_client_redirect(document: str, base_url: str) -> str | None:
    """Extract only explicit, static meta-refresh or JavaScript URL redirects."""
    parser = _MetaRefreshParser()
    try:
        parser.feed(document)
    except Exception:
        pass
    target = parser.target
    if not target:
        for pattern in _JS_REDIRECT_PATTERNS:
            match = pattern.search(document)
            if match:
                target = html.unescape(match.group(2).strip())
                break
    if not target:
        return None
    try:
        return _validate_url(urljoin(base_url, target))
    except ResolveError:
        return None


async def resolve_url(start_url: str) -> tuple[str, int, int]:
    current = _validate_url(start_url)
    visited: set[str] = set()
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(REQUEST_TIMEOUT),
        follow_redirects=False,
        trust_env=False,
        headers={"User-Agent": "Mozilla/5.0 (compatible; LinkNovaBot/0.2)"},
    ) as client:
        for hop in range(MAX_REDIRECTS + 1):
            if current in visited:
                raise ResolveError("Phát hiện vòng lặp chuyển hướng.")
            visited.add(current)
            parts = urlsplit(current)
            await _check_dns(parts.hostname or "")
            try:
                response = await client.get(current)
            except httpx.HTTPError as exc:
                raise ResolveError(f"Lỗi kết nối: {type(exc).__name__}") from exc

            if response.status_code in REDIRECT_CODES:
                location = response.headers.get("location")
                if not location:
                    return str(response.url), response.status_code, hop
                current = _validate_url(urljoin(current, location))
                continue

            content_type = response.headers.get("content-type", "").lower()
            if "text/html" in content_type and response.content:
                if len(response.content) > MAX_HTML_BYTES:
                    return str(response.url), response.status_code, hop
                encoding = response.encoding or "utf-8"
                target = extract_client_redirect(response.content.decode(encoding, errors="replace"),
                                                 str(response.url))
                if target:
                    current = target
                    continue
            return str(response.url), response.status_code, hop

    raise ResolveError(f"Vượt quá giới hạn {MAX_REDIRECTS} lần chuyển hướng.")
