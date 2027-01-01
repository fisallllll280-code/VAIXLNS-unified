"""Offline integrity validator for the pinned Agency Agents reference catalog.

This module never downloads, installs, or executes agent definitions.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY_PATH = ROOT / "config" / "agency_agents.registry.v1.json"


class CatalogValidationError(ValueError):
    pass


def load_and_validate(path: Path = REGISTRY_PATH) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise CatalogValidationError("REGISTRY_UNAVAILABLE_OR_INVALID") from exc

    if data.get("schema_version") != "1.0.0":
        raise CatalogValidationError("SCHEMA_VERSION_UNSUPPORTED")
    upstream = data.get("upstream", {})
    governance = data.get("governance", {})
    agents = data.get("agents")
    divisions = data.get("divisions")
    counts = data.get("counts", {})

    if upstream.get("repository") != "msitarzewski/agency-agents":
        raise CatalogValidationError("UPSTREAM_REPOSITORY_MISMATCH")
    commit = upstream.get("commit", "")
    if len(commit) != 40 or any(ch not in "0123456789abcdef" for ch in commit):
        raise CatalogValidationError("UPSTREAM_COMMIT_INVALID")
    if not isinstance(agents, list) or not isinstance(divisions, dict):
        raise CatalogValidationError("CATALOG_SHAPE_INVALID")
    if counts.get("agent_definition_count") != len(agents):
        raise CatalogValidationError("AGENT_COUNT_MISMATCH")
    if counts.get("division_count") != len(divisions):
        raise CatalogValidationError("DIVISION_COUNT_MISMATCH")

    seen_ids: set[str] = set()
    seen_paths: set[str] = set()
    per_division = {key: 0 for key in divisions}
    for agent in agents:
        agent_id = agent.get("id")
        division = agent.get("division")
        source_path = agent.get("source_path", "")
        blob_sha = agent.get("source_blob_sha", "")
        if not agent_id or agent_id in seen_ids:
            raise CatalogValidationError("AGENT_ID_MISSING_OR_DUPLICATED")
        if source_path in seen_paths or not source_path.startswith(f"{division}/"):
            raise CatalogValidationError("AGENT_SOURCE_PATH_INVALID_OR_DUPLICATED")
        if division not in divisions or not source_path.endswith(".md"):
            raise CatalogValidationError("AGENT_DIVISION_OR_EXTENSION_INVALID")
        if len(blob_sha) != 40 or any(ch not in "0123456789abcdef" for ch in blob_sha):
            raise CatalogValidationError("SOURCE_BLOB_SHA_INVALID")
        expected_prefix = f"https://github.com/msitarzewski/agency-agents/blob/{commit}/"
        if not agent.get("source_url", "").startswith(expected_prefix):
            raise CatalogValidationError("SOURCE_URL_NOT_PINNED")
        if agent.get("lifecycle_state") != "DISCOVERED_REFERENCE_ONLY":
            raise CatalogValidationError("AGENT_LIFECYCLE_NOT_REFERENCE_ONLY")
        if agent.get("enabled") is not False or agent.get("runnable") is not False:
            raise CatalogValidationError("AGENT_EXECUTION_MUST_REMAIN_DISABLED")
        if agent.get("installable_by_vaixlns") is not False or agent.get("required_scopes") != []:
            raise CatalogValidationError("AGENT_INSTALL_OR_SCOPE_POLICY_INVALID")
        seen_ids.add(agent_id)
        seen_paths.add(source_path)
        per_division[division] += 1

    if per_division != counts.get("agents_by_division"):
        raise CatalogValidationError("DIVISION_AGENT_COUNTS_MISMATCH")
    if governance.get("default_policy") != "DENY":
        raise CatalogValidationError("DEFAULT_POLICY_MUST_DENY")
    for key in (
        "source_content_vendored", "agent_execution_enabled",
        "agent_installation_enabled", "automatic_updates", "automatic_promotion",
        "external_calls", "shell_access", "secret_access", "production_mutations",
    ):
        if governance.get(key) is not False:
            raise CatalogValidationError(f"GOVERNANCE_FLAG_MUST_BE_FALSE:{key}")
    if governance.get("required_scopes") != []:
        raise CatalogValidationError("GLOBAL_SCOPES_MUST_BE_EMPTY")

    return {
        "status": "VALIDATED_REFERENCE_CATALOG_ONLY",
        "agent_count": len(agents),
        "division_count": len(divisions),
        "execution_enabled": False,
        "installation_enabled": False,
        "network_enabled": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=REGISTRY_PATH)
    args = parser.parse_args()
    try:
        result = load_and_validate(args.registry)
    except CatalogValidationError as exc:
        print(json.dumps({"status": "BLOCKED", "reason": str(exc)}, ensure_ascii=False))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
