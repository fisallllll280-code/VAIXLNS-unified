"""Multi-server federation inventory and health probing for VAIXLNS.

The manifest contains environment-variable names only. URLs and credentials stay
outside source control; probing is health-only and never grants execution rights.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from infra.vlns_server_client import ServerConfig, VLNSServerClient

_PREFIX = re.compile(r"^[A-Z][A-Z0-9_]{1,63}$")
_SERVER_ID = re.compile(r"^[a-z][a-z0-9-]{1,62}$")


class FederationRegistryError(ValueError):
    """Raised when the server endpoint manifest is invalid."""


class ServerFederation:
    def __init__(self, configs: list[ServerConfig]):
        ids = [item.server_id for item in configs]
        if len(ids) != len(set(ids)):
            raise FederationRegistryError("DUPLICATE_SERVER_ID")
        self.configs = tuple(configs)

    @classmethod
    def from_file(cls, path: str | Path) -> "ServerFederation":
        try:
            raw = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            raise FederationRegistryError("SERVER_MANIFEST_UNREADABLE") from None
        if not isinstance(raw, dict) or raw.get("schema_version") != "1.0":
            raise FederationRegistryError("UNSUPPORTED_SERVER_MANIFEST")
        rows = raw.get("servers")
        if not isinstance(rows, list):
            raise FederationRegistryError("SERVERS_MUST_BE_AN_ARRAY")
        configs: list[ServerConfig] = []
        for row in rows:
            if not isinstance(row, dict):
                raise FederationRegistryError("SERVER_ENTRY_MUST_BE_AN_OBJECT")
            server_id, prefix = row.get("id"), row.get("env_prefix")
            if not isinstance(server_id, str) or not _SERVER_ID.fullmatch(server_id):
                raise FederationRegistryError("INVALID_SERVER_ID")
            if not isinstance(prefix, str) or not _PREFIX.fullmatch(prefix):
                raise FederationRegistryError("INVALID_ENV_PREFIX")
            configs.append(ServerConfig.from_env(server_id, prefix))
        return cls(configs)

    def inventory(self) -> dict[str, Any]:
        return {
            "configured": sum(1 for item in self.configs if item.enabled and item.base_url),
            "total": len(self.configs),
            "servers": [
                {
                    "id": item.server_id,
                    "enabled": item.enabled,
                    "url_configured": bool(item.base_url),
                    "token_configured": bool(item.token),
                    "health_path": item.health_path,
                    "timeout_seconds": item.timeout_seconds,
                    "state": "configured_not_probed" if item.enabled and item.base_url
                    else "disabled" if not item.enabled else "configuration_missing",
                    "capabilities": ["health.read"],
                    "writes_enabled": False,
                }
                for item in self.configs
            ],
            "policy": {
                "default": "deny",
                "health_probe_only": True,
                "remote_execution_enabled": False,
                "secrets_returned": False,
            },
        }

    def probe_all(self) -> dict[str, Any]:
        results = {
            item.server_id: VLNSServerClient(item).health()
            for item in self.configs
        }
        return {
            "configured": sum(1 for item in self.configs if item.enabled and item.base_url),
            "healthy": sum(1 for result in results.values() if result.get("ok")),
            "servers": results,
            "policy": {
                "health_probe_only": True,
                "remote_execution_enabled": False,
                "writes_enabled": False,
            },
        }
