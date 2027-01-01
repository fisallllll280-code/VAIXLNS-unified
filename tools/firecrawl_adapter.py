"""Bounded, read-only Firecrawl v2 search adapter for the VAIXLNS research fabric.

The provider uses only POST /v2/search, requests web results only, and stores
search snippets as SECONDARY evidence. It does not scrape, crawl, monitor,
interact with websites, or mutate remote services.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import sha256
import json
import os
from typing import Any, Mapping, Protocol, Sequence
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from innovation_control.research_fabric import (
    EvidenceClass,
    ResearchQuery,
    SourceRecord,
)

SEARCH_URL = "https://api.firecrawl.dev/v2/search"
MAX_RESULTS_PER_QUERY = 10
MAX_QUERIES_PER_RUN = 12
MAX_RESPONSE_BYTES = 2 * 1024 * 1024


class FirecrawlTransport(Protocol):
    def post_json(
        self,
        url: str,
        payload: Mapping[str, Any],
        headers: Mapping[str, str],
        timeout: float,
    ) -> Mapping[str, Any]:
        ...


class UrllibFirecrawlTransport:
    """HTTPS-only transport restricted to Firecrawl's v2 search endpoint."""

    allowed_urls = frozenset({SEARCH_URL})

    def post_json(
        self,
        url: str,
        payload: Mapping[str, Any],
        headers: Mapping[str, str],
        timeout: float,
    ) -> Mapping[str, Any]:
        if url not in self.allowed_urls:
            raise PermissionError("FIRECRAWL_ENDPOINT_DENIED")
        body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        request = Request(url, data=body, headers=dict(headers), method="POST")
        try:
            with urlopen(request, timeout=timeout) as response:
                if response.status < 200 or response.status >= 300:
                    raise RuntimeError(f"FIRECRAWL_HTTP_STATUS_{response.status}")
                raw = response.read(MAX_RESPONSE_BYTES + 1)
        except HTTPError as exc:
            if exc.code == 401 or exc.code == 403:
                raise PermissionError("FIRECRAWL_AUTH_FAILED") from exc
            if exc.code == 402:
                raise RuntimeError("FIRECRAWL_PAYMENT_REQUIRED") from exc
            if exc.code == 429:
                raise RuntimeError("FIRECRAWL_RATE_LIMITED") from exc
            raise RuntimeError(f"FIRECRAWL_HTTP_STATUS_{exc.code}") from exc
        except URLError as exc:
            raise RuntimeError("FIRECRAWL_NETWORK_ERROR") from exc
        if len(raw) > MAX_RESPONSE_BYTES:
            raise RuntimeError("FIRECRAWL_RESPONSE_SIZE_LIMIT")
        try:
            result = json.loads(raw.decode("utf-8"))
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise RuntimeError("FIRECRAWL_INVALID_JSON") from exc
        if not isinstance(result, dict):
            raise RuntimeError("FIRECRAWL_RESPONSE_NOT_OBJECT")
        return result


@dataclass
class FirecrawlSearchProvider:
    """Read-only Firecrawl search provider compatible with the REDF SearchProvider."""

    api_key: str = field(default="", repr=False)
    provider_id: str = "firecrawl-search-v2-readonly"
    transport: FirecrawlTransport = field(default_factory=UrllibFirecrawlTransport)
    timeout_seconds: float = 15.0
    max_results: int = 5
    max_queries: int = MAX_QUERIES_PER_RUN
    _cache: dict[str, tuple[SourceRecord, ...]] = field(default_factory=dict, init=False, repr=False)
    _queries_seen: set[str] = field(default_factory=set, init=False, repr=False)

    def __post_init__(self) -> None:
        self.api_key = self.api_key or os.environ.get("FIRECRAWL_API_KEY", "")
        if not 1 <= self.max_results <= MAX_RESULTS_PER_QUERY:
            raise ValueError("FIRECRAWL_MAX_RESULTS_OUT_OF_RANGE")
        if not 1 <= self.max_queries <= MAX_QUERIES_PER_RUN:
            raise ValueError("FIRECRAWL_MAX_QUERIES_OUT_OF_RANGE")
        if not 1 <= self.timeout_seconds <= 30:
            raise ValueError("FIRECRAWL_TIMEOUT_OUT_OF_RANGE")

    def _headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": "VAIXLNS-Firecrawl-ReadOnly-Discovery/1.0",
        }
        if self.api_key:
            headers["Authorization"] = "Bearer " + self.api_key
        return headers

    @staticmethod
    def _text(value: Any) -> str:
        return value.strip() if isinstance(value, str) else ""

    def search(self, query: ResearchQuery, scopes: Sequence[str]) -> Sequence[SourceRecord]:
        query_text = self._text(query.text)
        if not query_text:
            return ()
        cache_key = " ".join(query_text.casefold().split())
        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached
        if cache_key not in self._queries_seen:
            if len(self._queries_seen) >= self.max_queries:
                raise RuntimeError("FIRECRAWL_QUERY_BUDGET_EXCEEDED")
            self._queries_seen.add(cache_key)

        response = self.transport.post_json(
            SEARCH_URL,
            {
                "query": query_text,
                "limit": self.max_results,
                "sources": [{"type": "web"}],
                "lane": "instant",
                "domainTools": False,
                "highlights": True,
            },
            self._headers(),
            self.timeout_seconds,
        )
        if response.get("success") is False:
            raise RuntimeError("FIRECRAWL_SEARCH_FAILED")
        data = response.get("data")
        if not isinstance(data, Mapping):
            raise RuntimeError("FIRECRAWL_SEARCH_DATA_MISSING")
        web_results = data.get("web")
        if web_results is None:
            web_results = []
        if not isinstance(web_results, list):
            raise RuntimeError("FIRECRAWL_WEB_RESULTS_INVALID")

        records: list[SourceRecord] = []
        for position, item in enumerate(web_results[: self.max_results], start=1):
            if not isinstance(item, Mapping):
                continue
            uri = self._text(item.get("url"))
            if not uri.startswith("https://"):
                continue
            title = self._text(item.get("title")) or uri
            snippet = (
                self._text(item.get("description"))
                or self._text(item.get("snippet"))
                or self._text(item.get("highlight"))
            )
            if not snippet:
                continue
            revision = (
                self._text(item.get("publishedDate"))
                or self._text(item.get("published_date"))
                or self._text(item.get("date"))
            )
            origin = sha256(f"{uri}\n{revision}".encode("utf-8")).hexdigest()
            records.append(
                SourceRecord(
                    title=title,
                    uri=uri,
                    content=snippet,
                    evidence_class=EvidenceClass.SECONDARY,
                    revision=revision,
                    origin_digest=origin,
                    metadata={
                        "provider": self.provider_id,
                        "query_id": query.query_id,
                        "query_purpose": query.purpose.value,
                        "result_position": str(position),
                        "read_only": "true",
                        "source_platform": "web",
                        "retrieval_mode": "firecrawl_search_snippet",
                        "snippet_only": "true",
                        "auth_mode": "api_key" if self.api_key else "keyless",
                    },
                )
            )
        result = tuple(records)
        self._cache[cache_key] = result
        return result


__all__ = [
    "FirecrawlSearchProvider",
    "FirecrawlTransport",
    "UrllibFirecrawlTransport",
]
