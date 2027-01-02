"""Validated unified integration discovery catalog; discovery never grants execution authority."""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CATALOG_PATH = ROOT / "config" / "unified-tool-integration-catalog.v1.json"
ALLOWED_DISCOVERY = {"DISCOVERED", "REGISTERED_DISCOVERY_ONLY"}
ALLOWED_RUNTIME = {"NOT_CONNECTED_OR_NOT_VERIFIED", "CONNECTED_NOT_VERIFIED", "HEALTH_CHECKED"}
ALLOWED_ADMISSION = {"NOT_ADMITTED", "SANDBOX_ONLY", "ADMITTED_READ_ONLY", "ADMITTED_WITH_APPROVAL"}

class CatalogError(ValueError):
    pass

class UnifiedIntegrationCatalog:
    def __init__(self, raw: dict[str, Any]):
        if not isinstance(raw, dict) or raw.get("schema_version") != "1.0.0":
            raise CatalogError("UNSUPPORTED_CATALOG_SCHEMA")
        policy = raw.get("policy")
        rows = raw.get("integrations")
        if not isinstance(policy, dict) or policy.get("default") != "deny" or policy.get("writes_enabled") is not False:
            raise CatalogError("UNSAFE_CATALOG_POLICY")
        if not isinstance(rows, list):
            raise CatalogError("INTEGRATIONS_MUST_BE_ARRAY")
        seen = set()
        for row in rows:
            if not isinstance(row, dict):
                raise CatalogError("INVALID_INTEGRATION_ENTRY")
            ident = row.get("id")
            if not isinstance(ident, str) or not ident or ident in seen:
                raise CatalogError("INVALID_OR_DUPLICATE_INTEGRATION_ID")
            seen.add(ident)
            if row.get("discovery_state") not in ALLOWED_DISCOVERY:
                raise CatalogError("INVALID_DISCOVERY_STATE")
            if row.get("runtime_state") not in ALLOWED_RUNTIME:
                raise CatalogError("INVALID_RUNTIME_STATE")
            if row.get("admission_state") not in ALLOWED_ADMISSION:
                raise CatalogError("INVALID_ADMISSION_STATE")
            if row.get("writes_enabled") is not False or row.get("approval_required") is not True:
                raise CatalogError("INTEGRATION_MUST_FAIL_CLOSED")
            if not isinstance(row.get("capabilities"), list) or not row["capabilities"]:
                raise CatalogError("CAPABILITIES_REQUIRED")
        self._raw = raw

    @classmethod
    def from_file(cls, path: str | Path = CATALOG_PATH) -> "UnifiedIntegrationCatalog":
        try:
            raw = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise CatalogError("CATALOG_UNREADABLE_OR_INVALID") from exc
        return cls(raw)

    def list(self, query: str = "", category: str = "") -> dict[str, Any]:
        q, cat = query.strip().casefold(), category.strip().casefold()
        rows = []
        for row in self._raw["integrations"]:
            haystack = " ".join([row["id"], row["name"], row["category"], *row["capabilities"], row["source"], row["notes"]]).casefold()
            if q and q not in haystack:
                continue
            if cat and row["category"].casefold() != cat:
                continue
            rows.append(dict(row))
        return {
            "catalog_id": self._raw["catalog_id"],
            "policy": dict(self._raw["policy"]),
            "summary": {
                "total": len(rows),
                "discovered_only": sum(x["discovery_state"] == "DISCOVERED" for x in rows),
                "registered_discovery_only": sum(x["discovery_state"] == "REGISTERED_DISCOVERY_ONLY" for x in rows),
                "connected_or_verified": sum(x["runtime_state"] in {"CONNECTED_NOT_VERIFIED", "HEALTH_CHECKED"} for x in rows),
                "admitted": sum(x["admission_state"] != "NOT_ADMITTED" for x in rows),
            },
            "integrations": rows,
        }
