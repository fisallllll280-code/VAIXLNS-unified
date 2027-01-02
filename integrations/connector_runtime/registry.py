"""Strict, dependency-free connector manifest loading and validation."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

_ID = re.compile(r"^[a-z][a-z0-9-]{1,62}$")
_ENV = re.compile(r"^[A-Z][A-Z0-9_]{1,127}$")
_ALLOWED_METHODS = {"GET"}


class RegistryError(ValueError):
    """Raised when a connector manifest is invalid."""


@dataclass(frozen=True)
class ConnectorSpec:
    connector_id: str
    display_name: str
    adapter: str
    base_url_env: str
    auth_token_env: str | None
    api_key_env: str | None
    api_key_header: str | None
    allowed_hosts: tuple[str, ...]
    allowed_paths: tuple[str, ...]
    methods: tuple[str, ...]
    timeout_seconds: float
    max_response_bytes: int
    enabled: bool
    mode: str


class ConnectorRegistry:
    """Immutable registry loaded from a JSON manifest."""

    def __init__(self, specs: dict[str, ConnectorSpec]):
        self._specs = dict(specs)

    @classmethod
    def from_file(cls, path: str | Path) -> "ConnectorRegistry":
        try:
            raw = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise RegistryError("MANIFEST_UNREADABLE_OR_INVALID_JSON") from exc
        return cls.from_dict(raw)

    @classmethod
    def from_dict(cls, raw: Any) -> "ConnectorRegistry":
        if not isinstance(raw, dict) or raw.get("schema_version") != "1.0.0":
            raise RegistryError("UNSUPPORTED_MANIFEST_SCHEMA")
        rows = raw.get("connectors")
        if not isinstance(rows, list):
            raise RegistryError("CONNECTORS_MUST_BE_AN_ARRAY")
        specs: dict[str, ConnectorSpec] = {}
        for row in rows:
            spec = cls._parse_spec(row)
            if spec.connector_id in specs:
                raise RegistryError("DUPLICATE_CONNECTOR_ID")
            specs[spec.connector_id] = spec
        return cls(specs)

    @staticmethod
    def _parse_spec(row: Any) -> ConnectorSpec:
        if not isinstance(row, dict):
            raise RegistryError("CONNECTOR_ENTRY_MUST_BE_AN_OBJECT")
        cid = row.get("id")
        if not isinstance(cid, str) or not _ID.fullmatch(cid):
            raise RegistryError("INVALID_CONNECTOR_ID")
        adapter = row.get("adapter")
        if adapter != "readonly-http-json":
            raise RegistryError("UNSUPPORTED_ADAPTER")
        env_name = row.get("base_url_env")
        if not isinstance(env_name, str) or not _ENV.fullmatch(env_name):
            raise RegistryError("INVALID_BASE_URL_ENV")
        token_env = row.get("auth_token_env")
        if token_env is not None and (not isinstance(token_env, str) or not _ENV.fullmatch(token_env)):
            raise RegistryError("INVALID_AUTH_TOKEN_ENV")
        api_key_env = row.get("api_key_env")
        if api_key_env is not None and (not isinstance(api_key_env, str) or not _ENV.fullmatch(api_key_env)):
            raise RegistryError("INVALID_API_KEY_ENV")
        api_key_header = row.get("api_key_header")
        if api_key_env is not None and api_key_header not in {"apikey", "x-api-key"}:
            raise RegistryError("INVALID_API_KEY_HEADER")
        if api_key_env is None and api_key_header is not None:
            raise RegistryError("API_KEY_HEADER_WITHOUT_ENV")
        hosts = row.get("allowed_hosts")
        paths = row.get("allowed_paths")
        methods = row.get("methods")
        if not isinstance(hosts, list) or not hosts or any(not isinstance(x, str) or not x or "/" in x for x in hosts):
            raise RegistryError("INVALID_ALLOWED_HOSTS")
        if not isinstance(paths, list) or not paths or any(not isinstance(x, str) or not x.startswith("/") or "://" in x or ".." in x.split("/") for x in paths):
            raise RegistryError("INVALID_ALLOWED_PATHS")
        if not isinstance(methods, list) or not methods or any(x not in _ALLOWED_METHODS for x in methods):
            raise RegistryError("WRITE_METHODS_ARE_NOT_ENABLED")
        timeout = row.get("timeout_seconds", 3)
        limit = row.get("max_response_bytes", 1000000)
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not 0 < timeout <= 30:
            raise RegistryError("INVALID_TIMEOUT")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 5_000_000:
            raise RegistryError("INVALID_RESPONSE_LIMIT")
        enabled = row.get("enabled", False)
        mode = row.get("mode", "read-only")
        if not isinstance(enabled, bool) or mode != "read-only":
            raise RegistryError("CONNECTORS_MUST_START_DISABLED_OR_READ_ONLY")
        name = row.get("display_name")
        if not isinstance(name, str) or not name.strip():
            raise RegistryError("DISPLAY_NAME_REQUIRED")
        return ConnectorSpec(
            connector_id=cid, display_name=name.strip(), adapter=adapter,
            base_url_env=env_name, auth_token_env=token_env, api_key_env=api_key_env,
            api_key_header=api_key_header, allowed_hosts=tuple(hosts), allowed_paths=tuple(paths),
            methods=tuple(methods), timeout_seconds=float(timeout),
            max_response_bytes=limit, enabled=enabled, mode=mode,
        )

    def get(self, connector_id: str) -> ConnectorSpec:
        try:
            return self._specs[connector_id]
        except KeyError as exc:
            raise RegistryError("CONNECTOR_NOT_REGISTERED") from exc

    def list(self) -> list[ConnectorSpec]:
        return [self._specs[key] for key in sorted(self._specs)]

    def summary(self) -> dict[str, Any]:
        return {
            "count": len(self._specs),
            "enabled": sum(1 for x in self._specs.values() if x.enabled),
            "read_only_only": True,
            "connectors": [
                {"id": x.connector_id, "display_name": x.display_name,
                 "enabled": x.enabled, "mode": x.mode,
                 "adapter": x.adapter, "allowed_paths": list(x.allowed_paths)}
                for x in self.list()
            ],
        }
