"""Read-only Firecrawl v2 adapter for VAIXLNS Website Intelligence.

Credentials are injected from the runtime environment and never serialized.
The adapter performs discovery, scrape and crawl-status reads only.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from ipaddress import ip_address
import json
import os
import re
import socket
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


API_BASE = "https://api.firecrawl.dev/v2"
MAX_RESPONSE_BYTES = 5_000_000


class FirecrawlError(RuntimeError):
    """Sanitized provider error; never contains request headers or secrets."""

    def __init__(self, code: str, status: int | None = None):
        self.code, self.status = code, status
        super().__init__(code if status is None else f"{code} (HTTP {status})")


@dataclass(frozen=True)
class FirecrawlConfig:
    api_key: str = field(repr=False)
    timeout_seconds: float = 30.0
    max_pages: int = 100
    max_depth: int = 3

    def validate(self) -> None:
        if not self.api_key or "\n" in self.api_key or "\r" in self.api_key:
            raise FirecrawlError("FIRECRAWL_API_KEY_MISSING_OR_INVALID")
        if not 1 <= self.timeout_seconds <= 90:
            raise FirecrawlError("TIMEOUT_OUT_OF_RANGE")
        if not 1 <= self.max_pages <= 250:
            raise FirecrawlError("MAX_PAGES_OUT_OF_RANGE")
        if not 0 <= self.max_depth <= 5:
            raise FirecrawlError("MAX_DEPTH_OUT_OF_RANGE")

    @classmethod
    def from_env(cls, env=None) -> "FirecrawlConfig":
        values = os.environ if env is None else env
        key = values.get("FIRECRAWL_API_KEY", "")
        config = cls(api_key=key)
        config.validate()
        return config


@dataclass(frozen=True)
class HttpResult:
    status: int
    body: bytes


Transport = Callable[[str, str, dict[str, str], bytes | None, float], HttpResult]


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _default_transport(method: str, url: str, headers: dict[str, str],
                       body: bytes | None, timeout: float) -> HttpResult:
    request = Request(url, data=body, headers=headers, method=method)
    opener = build_opener(_NoRedirect())
    try:
        with opener.open(request, timeout=timeout) as response:
            payload = response.read(MAX_RESPONSE_BYTES + 1)
            return HttpResult(response.status, payload)
    except HTTPError as exc:
        payload = exc.read(MAX_RESPONSE_BYTES + 1)
        return HttpResult(exc.code, payload)
    except (URLError, TimeoutError, OSError) as exc:
        raise FirecrawlError("PROVIDER_TRANSPORT_FAILED") from exc


def validate_target_url(url: str, resolver=socket.getaddrinfo) -> str:
    """Reject malformed, credential-bearing, local and non-public targets."""
    if not isinstance(url, str) or len(url) > 2048:
        raise FirecrawlError("TARGET_URL_INVALID")
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        raise FirecrawlError("HTTP_URL_REQUIRED")
    if parts.username or parts.password:
        raise FirecrawlError("TARGET_URL_CREDENTIALS_FORBIDDEN")
    if parts.port and parts.port not in ({80} if parts.scheme == "http" else {443}):
        raise FirecrawlError("TARGET_NON_STANDARD_PORT_FORBIDDEN")
    host = parts.hostname.lower()
    if host == "localhost" or host.endswith(".localhost"):
        raise FirecrawlError("TARGET_LOCAL_HOST_FORBIDDEN")
    try:
        addresses = [ip_address(host)]
    except ValueError:
        try:
            records = resolver(host, None, type=socket.SOCK_STREAM)
            addresses = [ip_address(item[4][0]) for item in records]
        except Exception as exc:
            raise FirecrawlError("TARGET_DNS_RESOLUTION_FAILED") from exc
    if not addresses or any(not item.is_global for item in addresses):
        raise FirecrawlError("TARGET_NON_PUBLIC_ADDRESS_FORBIDDEN")
    return url


class FirecrawlClient:
    """Bounded Firecrawl v2 client: map, scrape and crawl status."""

    def __init__(self, config: FirecrawlConfig, *, transport: Transport | None = None,
                 resolver=socket.getaddrinfo):
        config.validate()
        self._config = config
        self._transport = transport or _default_transport
        self._resolver = resolver

    @classmethod
    def from_env(cls, *, transport: Transport | None = None,
                 resolver=socket.getaddrinfo) -> "FirecrawlClient":
        return cls(FirecrawlConfig.from_env(), transport=transport, resolver=resolver)

    def _request(self, method: str, path: str, payload: dict | None = None) -> dict:
        if not path.startswith("/") or ".." in path.split("/"):
            raise FirecrawlError("PROVIDER_PATH_INVALID")
        body = None if payload is None else json.dumps(
            payload, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")
        headers = {
            "Authorization": "Bearer " + self._config.api_key,
            "Accept": "application/json",
        }
        if body is not None:
            headers["Content-Type"] = "application/json"
        result = self._transport(
            method, API_BASE + path, headers, body, self._config.timeout_seconds
        )
        if len(result.body) > MAX_RESPONSE_BYTES:
            raise FirecrawlError("PROVIDER_RESPONSE_TOO_LARGE", result.status)
        if result.status in {301, 302, 303, 307, 308}:
            raise FirecrawlError("PROVIDER_REDIRECT_REJECTED", result.status)
        if result.status == 401:
            raise FirecrawlError("PROVIDER_AUTHENTICATION_FAILED", 401)
        if result.status == 403:
            raise FirecrawlError("PROVIDER_PERMISSION_DENIED", 403)
        if result.status == 429:
            raise FirecrawlError("PROVIDER_RATE_LIMITED", 429)
        if result.status < 200 or result.status >= 300:
            raise FirecrawlError("PROVIDER_REQUEST_FAILED", result.status)
        try:
            decoded = json.loads(result.body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise FirecrawlError("PROVIDER_RESPONSE_INVALID_JSON", result.status) from exc
        if not isinstance(decoded, dict):
            raise FirecrawlError("PROVIDER_RESPONSE_SHAPE_INVALID", result.status)
        return decoded

    def map(self, url: str, *, limit: int = 500) -> dict:
        target = validate_target_url(url, self._resolver)
        if not 1 <= limit <= 5000:
            raise FirecrawlError("MAP_LIMIT_OUT_OF_RANGE")
        return self._request("POST", "/map", {
            "url": target, "limit": limit, "includeSubdomains": False,
        })

    def scrape(self, url: str) -> dict:
        target = validate_target_url(url, self._resolver)
        return self._request("POST", "/scrape", {
            "url": target, "formats": ["html", "markdown"],
            "onlyMainContent": False,
        })

    def start_crawl(self, url: str, *, max_pages: int | None = None,
                    max_depth: int | None = None) -> dict:
        target = validate_target_url(url, self._resolver)
        pages = self._config.max_pages if max_pages is None else max_pages
        depth = self._config.max_depth if max_depth is None else max_depth
        if not 1 <= pages <= 250:
            raise FirecrawlError("MAX_PAGES_OUT_OF_RANGE")
        if not 0 <= depth <= 5:
            raise FirecrawlError("MAX_DEPTH_OUT_OF_RANGE")
        return self._request("POST", "/crawl", {
            "url": target,
            "limit": pages,
            "maxDepth": depth,
            "allowExternalLinks": False,
            "allowSubdomains": False,
            "scrapeOptions": {"formats": ["html", "markdown"]},
        })

    def crawl_status(self, crawl_id: str) -> dict:
        if not isinstance(crawl_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", crawl_id):
            raise FirecrawlError("CRAWL_ID_INVALID")
        return self._request("GET", "/crawl/" + crawl_id)
