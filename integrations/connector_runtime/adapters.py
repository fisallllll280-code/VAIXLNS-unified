"""Fail-closed HTTP JSON adapter; no arbitrary URLs or write methods."""
from __future__ import annotations

import json
import os
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .registry import ConnectorSpec


class ConnectorError(RuntimeError):
    """Safe connector failure code; never contains credentials or response bodies."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class ReadOnlyHttpAdapter:
    def __init__(self, spec: ConnectorSpec, environ: dict[str, str] | None = None):
        self.spec = spec
        self.environ = os.environ if environ is None else environ
        self._opener = build_opener(_NoRedirect)

    def get_json(self, path: str) -> dict[str, Any]:
        if not self.spec.enabled:
            raise ConnectorError("CONNECTOR_DISABLED")
        if path not in self.spec.allowed_paths:
            raise ConnectorError("PATH_NOT_ALLOWED")
        if "GET" not in self.spec.methods:
            raise ConnectorError("METHOD_NOT_ALLOWED")
        base = self.environ.get(self.spec.base_url_env, "").rstrip("/")
        parsed = urlparse(base)
        if not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ConnectorError("INVALID_BASE_URL")
        loopback = parsed.hostname.lower() in {"localhost", "127.0.0.1", "::1"}
        if parsed.scheme != "https" and not (parsed.scheme == "http" and loopback):
            raise ConnectorError("HTTPS_REQUIRED")
        host = parsed.hostname.lower()
        allowed = any(
            host == rule.lower() or (
                rule.startswith("*.") and host.endswith(rule[1:].lower())
                and host != rule[2:].lower()
            )
            for rule in self.spec.allowed_hosts
        )
        if not allowed:
            raise ConnectorError("HOST_NOT_ALLOWED")
        token = self.environ.get(self.spec.auth_token_env, "") if self.spec.auth_token_env else ""
        headers = {"Accept": "application/json"}
        if token:
            headers["Authorization"] = "Bearer " + token
        if self.spec.api_key_env and self.spec.api_key_header:
            api_key = self.environ.get(self.spec.api_key_env, "")
            if api_key:
                headers[self.spec.api_key_header] = api_key
        request = Request(base + path, headers=headers, method="GET")
        try:
            with self._opener.open(request, timeout=self.spec.timeout_seconds) as response:
                body = response.read(self.spec.max_response_bytes + 1)
                if len(body) > self.spec.max_response_bytes:
                    raise ConnectorError("RESPONSE_TOO_LARGE")
                value = json.loads(body.decode("utf-8"))
                if not isinstance(value, dict):
                    raise ConnectorError("JSON_OBJECT_REQUIRED")
                return value
        except HTTPError as exc:
            if 300 <= exc.code < 400:
                raise ConnectorError("REDIRECT_BLOCKED") from None
            if exc.code == 401 or exc.code == 403:
                raise ConnectorError("AUTHORIZATION_FAILED") from None
            raise ConnectorError("REMOTE_HTTP_ERROR") from None
        except ConnectorError:
            raise
        except (URLError, TimeoutError, OSError):
            raise ConnectorError("REMOTE_UNAVAILABLE") from None
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ConnectorError("INVALID_JSON_RESPONSE") from None
