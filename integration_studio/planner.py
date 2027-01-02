"""Read-only plan generator for the Ω∞ Integration & Execution Studio.

This module inspects repository manifests only. It never contacts providers,
creates infrastructure, reads secret values, or performs external writes.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
STUDIO_MANIFEST = ROOT / "config" / "omega-integration-studio.v1.json"
CONNECTOR_MANIFEST = ROOT / "integrations" / "connector-registry.json"
TOOLCHAIN_MANIFEST = ROOT / "config" / "dev-studio-toolchain.v1.json"


class PlanError(ValueError):
    """Raised when required repository manifests are invalid."""


def _load(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise PlanError(f"MANIFEST_UNAVAILABLE:{path.relative_to(ROOT)}") from exc
    if not isinstance(value, dict):
        raise PlanError(f"MANIFEST_NOT_OBJECT:{path.relative_to(ROOT)}")
    return value


def build_plan(root: Path = ROOT) -> dict[str, Any]:
    studio = _load(root / "config" / "omega-integration-studio.v1.json")
    connectors = _load(root / "integrations" / "connector-registry.json")
    toolchain = _load(root / "config" / "dev-studio-toolchain.v1.json")
    if studio.get("id") != "VAIXLNS-OMEGA-INTEGRATION-EXECUTION-STUDIO-001":
        raise PlanError("UNEXPECTED_STUDIO_ID")
    policy = studio.get("policy", {})
    required_true = (
        "default_deny", "reuse_existing_components", "inspect_before_create",
        "remote_actions_require_per_action_approval", "secrets_server_side_only",
        "no_main_changes", "no_publish", "no_merge", "no_deploy",
        "no_auto_purchase", "no_permission_escalation", "no_delete",
        "canonical_promotion_requires_separate_authority",
    )
    if any(policy.get(key) is not True for key in required_true):
        raise PlanError("SAFETY_POLICY_MUST_FAIL_CLOSED")
    if studio.get("approval_policy") != "each" or studio.get("execution_mode") != "plan-only":
        raise PlanError("UNAPPROVED_EXECUTION_MODE")
    connector_rows = connectors.get("connectors", [])
    tool_rows = toolchain.get("tools", [])
    if not isinstance(connector_rows, list) or not isinstance(tool_rows, list):
        raise PlanError("UPSTREAM_REGISTRY_SHAPE_INVALID")
    enabled_connectors = [row.get("id") for row in connector_rows if row.get("enabled") is True]
    planned = []
    for stream in studio.get("workstreams", []):
        planned.append({
            "id": stream["id"],
            "owner": stream["owner"],
            "mode": stream["mode"],
            "status": stream["status"],
            "execution_authority": "none",
        })
    return {
        "schema_version": "1.0.0",
        "studio_id": studio["id"],
        "scope": studio["scope"],
        "runtime_targets": studio["runtime_targets"],
        "approval_policy": studio["approval_policy"],
        "execution_mode": "plan-only",
        "safety": {
            "default_deny": True,
            "remote_writes": False,
            "resource_provisioning": False,
            "secrets_read": False,
            "main_modified": False,
            "publish_merge_deploy": False,
        },
        "repository_inventory": {
            "reused_components": studio.get("existing_components", []),
            "connector_registry_entries": len(connector_rows),
            "enabled_connector_ids": enabled_connectors,
            "toolchain_catalog_entries": len(tool_rows),
        },
        "providers": studio.get("providers", []),
        "workstreams": planned,
        "verification": studio.get("verification", {}),
        "next_gates": [
            "validate_repo_manifests",
            "run_contract_tests",
            "configure_provider_secrets_server_side",
            "obtain_per_action_approval_for_each_live_probe",
            "validate_local_runtime",
            "validate_cloud_runtime",
            "independent_security_and_evidence_review",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a read-only Ω∞ integration plan.")
    parser.add_argument("--output", help="Optional JSON output path.")
    args = parser.parse_args()
    report = build_plan()
    rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        Path(args.output).write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
