"""Bounded, read-only Product Hunt API v2 discovery adapter.

Uses the official GraphQL endpoint with client-credentials OAuth (public scope).
It only issues HTTPS POST requests to the two fixed Product Hunt endpoints and
never calls Product Hunt mutations or stores credentials in output artifacts.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import sha256
import json
import os
import re
from typing import Any, Mapping, Protocol, Sequence
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from innovation_control.research_fabric import (
    EvidenceClass,
    ResearchQuery,
    SourceRecord,
)

TOKEN_URL = "https://api.producthunt.com/v2/oauth/token"
GRAPHQL_URL = "https://api.producthunt.com/v2/api/graphql"
MAX_PAGE_SIZE = 25
MAX_PAGES = 3
MAX_RESPONSE_BYTES = 2 * 1024 * 1024


class ProductHuntTransport(Protocol):
    def post_json(self, url: str, payload: Mapping[str, Any],
                  headers: Mapping[str, str], timeout: float) -> Mapping[str, Any]:
        ...


class UrllibProductHuntTransport:
    """HTTPS-only transport restricted to official Product Hunt API endpoints."""

    allowed_urls = frozenset({TOKEN_URL, GRAPHQL_URL})

    def post_json(self, url: str, payload: Mapping[str, Any],
                  headers: Mapping[str, str], timeout: float) -> Mapping[str, Any]:
        if url not in self.allowed_urls:
            raise PermissionError("PRODUCT_HUNT_ENDPOINT_DENIED")
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        request = Request(url, data=body, headers=dict(headers), method="POST")
        try:
            with urlopen(request, timeout=timeout) as response:
                if response.status < 200 or response.status >= 300:
                    raise RuntimeError(f"PRODUCT_HUNT_HTTP_STATUS_{response.status}")
                raw = response.read(MAX_RESPONSE_BYTES + 1)
        except HTTPError as exc:
            raise RuntimeError(f"PRODUCT_HUNT_HTTP_STATUS_{exc.code}") from exc
        except URLError as exc:
            raise RuntimeError("PRODUCT_HUNT_NETWORK_ERROR") from exc
        if len(raw) > MAX_RESPONSE_BYTES:
            raise RuntimeError("PRODUCT_HUNT_RESPONSE_SIZE_LIMIT")
        try:
            result = json.loads(raw.decode("utf-8"))
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise RuntimeError("PRODUCT_HUNT_INVALID_JSON") from exc
        if not isinstance(result, dict):
            raise RuntimeError("PRODUCT_HUNT_RESPONSE_NOT_OBJECT")
        return result


def _terms(value: str) -> tuple[str, ...]:
    return tuple(sorted({x.casefold() for x in re.findall(r"[^\\W_][\\w.-]{2,}", value, flags=re.UNICODE)}))


@dataclass
class ProductHuntSearchProvider:
    """Read-only Product Hunt search provider compatible with the REDF SearchProvider."""

    client_id: str = field(default="", repr=False)
    client_secret: str = field(default="", repr=False)
    provider_id: str = "product-hunt-api-v2-readonly"
    transport: ProductHuntTransport = field(default_factory=UrllibProductHuntTransport)
    timeout_seconds: float = 15.0
    page_size: int = 25
    max_pages: int = 2
    _access_token: str = field(default="", init=False, repr=False)
    _posts_cache: tuple[Mapping[str, Any], ...] | None = field(default=None, init=False, repr=False)

    def __post_init__(self) -> None:
        self.client_id = self.client_id or os.environ.get("PRODUCT_HUNT_CLIENT_ID", "")
        self.client_secret = self.client_secret or os.environ.get("PRODUCT_HUNT_CLIENT_SECRET", "")
        if not self.client_id or not self.client_secret:
            raise ValueError("PRODUCT_HUNT_CLIENT_CREDENTIALS_REQUIRED")
        if not 1 <= self.page_size <= MAX_PAGE_SIZE:
            raise ValueError("PRODUCT_HUNT_PAGE_SIZE_OUT_OF_RANGE")
        if not 1 <= self.max_pages <= MAX_PAGES:
            raise ValueError("PRODUCT_HUNT_MAX_PAGES_OUT_OF_RANGE")
        if not 1 <= self.timeout_seconds <= 30:
            raise ValueError("PRODUCT_HUNT_TIMEOUT_OUT_OF_RANGE")

    def _headers(self, token: str | None = None) -> dict[str, str]:
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": "VAIXLNS-ProductHunt-ReadOnly-Discovery/1.0",
        }
        if token:
            headers["Authorization"] = "Bearer " + token
        return headers

    def _token(self) -> str:
        if self._access_token:
            return self._access_token
        response = self.transport.post_json(
            TOKEN_URL,
            {
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "grant_type": "client_credentials",
            },
            self._headers(),
            self.timeout_seconds,
        )
        token = response.get("access_token")
        scope = response.get("scope", "public")
        if not isinstance(token, str) or not token:
            raise RuntimeError("PRODUCT_HUNT_ACCESS_TOKEN_MISSING")
        if scope not in ("public", None):
            raise PermissionError("PRODUCT_HUNT_SCOPE_MUST_BE_PUBLIC_ONLY")
        self._access_token = token
        return token

    def _fetch_posts(self) -> tuple[Mapping[str, Any], ...]:
        if self._posts_cache is not None:
            return self._posts_cache
        token = self._token()
        query = """
        query VAIXLNSReadOnlyPosts($first: Int!, $after: String) {
          posts(first: $first, after: $after) {
            edges {
              node { id name tagline url website createdAt }
            }
            pageInfo { endCursor hasNextPage }
          }
        }
        """
        cursor = None
        posts: list[Mapping[str, Any]] = []
        for _ in range(self.max_pages):
            response = self.transport.post_json(
                GRAPHQL_URL,
                {"query": query, "variables": {"first": self.page_size, "after": cursor}},
                self._headers(token),
                self.timeout_seconds,
            )
            if response.get("errors"):
                # Do not log GraphQL request payloads or authorization details.
                raise RuntimeError("PRODUCT_HUNT_GRAPHQL_QUERY_FAILED")
            data = response.get("data")
            connection = data.get("posts") if isinstance(data, Mapping) else None
            if not isinstance(connection, Mapping):
                raise RuntimeError("PRODUCT_HUNT_POSTS_CONNECTION_MISSING")
            edges = connection.get("edges", [])
            if not isinstance(edges, list):
                raise RuntimeError("PRODUCT_HUNT_POST_EDGES_INVALID")
            for edge in edges:
                node = edge.get("node") if isinstance(edge, Mapping) else None
                if isinstance(node, Mapping) and node.get("id") is not None and node.get("name"):
                    posts.append(dict(node))
            page_info = connection.get("pageInfo", {})
            if not isinstance(page_info, Mapping) or page_info.get("hasNextPage") is not True:
                break
            next_cursor = page_info.get("endCursor")
            if not isinstance(next_cursor, str) or not next_cursor or next_cursor == cursor:
                raise RuntimeError("PRODUCT_HUNT_PAGINATION_CURSOR_INVALID")
            cursor = next_cursor
        self._posts_cache = tuple(posts)
        return self._posts_cache

    def search(self, query: ResearchQuery, scopes: Sequence[str]) -> Sequence[SourceRecord]:
        terms = _terms(query.text)
        if not terms:
            return ()
        selected: list[tuple[int, Mapping[str, Any]]] = []
        for post in self._fetch_posts():
            searchable = " ".join(str(post.get(key, "")) for key in ("name", "tagline", "website", "url")).casefold()
            score = sum(searchable.count(term) for term in terms)
            if score:
                selected.append((score, post))
        selected.sort(key=lambda item: (-item[0], str(item[1].get("id", ""))))
        records: list[SourceRecord] = []
        for score, post in selected[:10]:
            canonical = json.dumps(dict(post), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            post_url = post.get("url")
            if not isinstance(post_url, str) or not post_url.startswith("https://www.producthunt.com/"):
                post_url = "https://www.producthunt.com/"
            revision = str(post.get("id"))
            records.append(SourceRecord(
                title=str(post.get("name")),
                uri=post_url,
                content=canonical,
                evidence_class=EvidenceClass.SECONDARY,
                revision=revision,
                origin_digest=sha256((post_url + "\n" + revision).encode("utf-8")).hexdigest(),
                metadata={
                    "provider": self.provider_id,
                    "product_hunt_post_id": revision,
                    "query_id": query.query_id,
                    "query_purpose": query.purpose.value,
                    "relevance_score": str(score),
                    "read_only": "true",
                    "source_platform": "Product Hunt",
                },
            ))
        return tuple(records)


__all__ = ["ProductHuntSearchProvider", "ProductHuntTransport", "UrllibProductHuntTransport"]
