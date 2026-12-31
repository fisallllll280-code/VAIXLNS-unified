"""Read-only OpenHands Agent Server probe for the VAIXLNS integration fabric.

This adapter checks service health and version metadata only. It does not create
conversations, execute commands, access workspaces, or grant execution authority.
"""
from __future__ import annotations

import json
import os
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


_MAX_RESPONSE_BYTES = 256 * 1024
_ALLOWED_INFO_FIELDS = ("version", "uptime", "status", "tool_names")


class _NoRedirect(HTTPRedirectHandler):
    """Do not forward session credentials to a redirect target."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001
        return None


class OpenHandsAgentServerAdapter:
    """Bounded, read-only health adapter for an OpenHands Agent Server."""

    def __init__(
        self,
        base_url: str | None = None,
        session_api_key: str | None = None,
        timeout_seconds: float = 5.0,
        opener: Any | None = None,
    ) -> None:
        if timeout_seconds <= 0 or timeout_seconds > 30:
            raise ValueError("TIMEOUT_OUT_OF_RANGE")
        raw_url = (base_url or os.getenv("VX_OPENHANDS_AGENT_SERVER_URL", "")).strip()
        self.base_url = self._validate_base_url(raw_url) if raw_url else None
        self._session_api_key = (
            session_api_key
            if session_api_key is not None
            else os.getenv("VX_OPENHANDS_SESSION_API_KEY")
        )
        self.timeout_seconds = float(timeout_seconds)
        self._opener = opener or build_opener(_NoRedirect())

    @staticmethod
    def _validate_base_url(value: str) -> str:
        parsed = urlsplit(value)
        if parsed.scheme not in ("https", "http") or not parsed.hostname:
            raise ValueError("INVALID_AGENT_SERVER_URL")
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("INVALID_AGENT_SERVER_URL")
        if parsed.scheme == "http" and parsed.hostname not in (
            "localhost", "127.0.0.1", "::1"
        ):
            raise ValueError("HTTPS_REQUIRED_FOR_REMOTE_AGENT_SERVER")
        path = parsed.path.rstrip("/")
        return urlunsplit((parsed.scheme, parsed.netloc, path, "", ""))

    @property
    def configured(self) -> bool:
        return self.base_url is not None

    def _get(self, path: str) -> tuple[int, bytes]:
        if not self.base_url:
            raise RuntimeError("NOT_CONFIGURED")
        request = Request(
            self.base_url + path,
            headers={
                "Accept": "application/json",
                "User-Agent": "VAIXLNS-OpenHands-Probe/1.0",
            },
            method="GET",
        )
        if self._session_api_key:
            request.add_header("X-Session-API-Key", self._session_api_key)
        with self._opener.open(request, timeout=self.timeout_seconds) as response:
            status = int(getattr(response, "status", response.getcode()))
            body = response.read(_MAX_RESPONSE_BYTES + 1)
        if len(body) > _MAX_RESPONSE_BYTES:
            raise ValueError("RESPONSE_TOO_LARGE")
        return status, body

    @staticmethod
    def _json_object(body: bytes) -> dict[str, Any]:
        if not body:
            return {}
        try:
            value = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return {}
        return value if isinstance(value, dict) else {}

    def probe(self) -> dict[str, Any]:
        """Check /health and /server_info without performing agent operations."""
        if not self.configured:
            return {
                "status": "not_configured",
                "provider": "openhands.agent_server",
                "integration_lifecycle": "DISCOVERED",
                "authority": "none",
            }
        try:
            health_status, health_body = self._get("/health")
            if not 200 <= health_status < 300:
                return self._failure("health_unavailable")
            health_payload = self._json_object(health_body)

            info_status, info_body = self._get("/server_info")
            if not 200 <= info_status < 300:
                return self._failure("server_info_unavailable")
            info_payload = self._json_object(info_body)
            safe_info = {
                key: info_payload[key]
                for key in _ALLOWED_INFO_FIELDS
                if key in info_payload and isinstance(
                    info_payload[key], (str, int, float, bool, list)
                )
            }
            return {
                "status": "health_check_passed",
                "provider": "openhands.agent_server",
                "health": "healthy",
                "health_payload": {
                    key: health_payload[key]
                    for key in ("status", "message")
                    if key in health_payload and isinstance(health_payload[key], str)
                },
                "server_info": safe_info,
                "integration_lifecycle": "DISCOVERED",
                "authority": "none",
                "capabilities_used": ["agent.health.read"],
            }
        except HTTPError as exc:
            # Do not expose response bodies, request URLs, or credential material.
            return self._failure("http_error", http_status=int(exc.code))
        except (URLError, TimeoutError, OSError):
            return self._failure("connection_error")
        except (ValueError, RuntimeError):
            return self._failure("invalid_or_unavailable_response")

    @staticmethod
    def _failure(reason: str, http_status: int | None = None) -> dict[str, Any]:
        result: dict[str, Any] = {
            "status": "unavailable",
            "provider": "openhands.agent_server",
            "reason": reason,
            "integration_lifecycle": "DISCOVERED",
            "authority": "none",
        }
        if http_status is not None:
            result["http_status"] = http_status
        return result
