"""Evidence-aware VAIXLNS integration audit and bounded local completion.

This module never upgrades a declared capability to connected/verified. It reports
what the local runtime can actually observe and limits automatic work to local,
reversible maintenance tasks.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


def _read_json(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    try:
        raw = path.read_bytes()
        value = json.loads(raw.decode("utf-8"))
        if not isinstance(value, dict):
            return None, "ROOT_MUST_BE_OBJECT"
        return value, hashlib.sha256(raw).hexdigest()
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return None, type(exc).__name__


def audit_system(
    root: str | Path,
    integrations_status: dict[str, Any],
    provider_status: dict[str, Any],
    workspace_overview: dict[str, Any],
    runtime_status: dict[str, Any],
    agents: list[dict[str, Any]],
) -> dict[str, Any]:
    root_path = Path(root).resolve()
    platform, platform_hash = _read_json(root_path / "config" / "platform-capabilities.registry.json")
    integrations, integrations_hash = _read_json(root_path / "config" / "integrations.registry.json")
    findings: list[dict[str, Any]] = []

    if platform is None:
        findings.append({"id": "platform-registry-invalid", "severity": "critical",
                         "state": "blocked", "evidence": "config/platform-capabilities.registry.json",
                         "next_action": "Repair the registry JSON and validate its schema."})
    if integrations is None:
        findings.append({"id": "integration-registry-invalid", "severity": "critical",
                         "state": "blocked", "evidence": "config/integrations.registry.json",
                         "next_action": "Repair the integration registry JSON and validate its schema."})

    capability_rows = []
    suites = (platform or {}).get("capability_suites", [])
    for suite in suites:
        for capability in suite.get("capabilities", []):
            state = str(capability.get("state", "unknown")).lower()
            capability_rows.append({"suite": suite.get("suite_id"), "id": capability.get("id"),
                                    "declared_state": state, "verified_live": False})
            if state not in {"verified", "connected"}:
                findings.append({
                    "id": "capability:" + str(capability.get("id", "unknown")),
                    "severity": "high" if capability.get("mode") in {"external_write", "secret_write"} else "medium",
                    "state": "not_live_verified",
                    "evidence": "config/platform-capabilities.registry.json",
                    "next_action": "Implement or connect a scoped adapter, run contract tests, and attach runtime evidence.",
                })

    connector_rows = integrations_status.get("connectors", [])
    for connector in connector_rows:
        state = connector.get("state", "unknown")
        if state not in {"connected", "verified", "healthy"}:
            findings.append({"id": "connector:" + str(connector.get("id", "unknown")),
                             "severity": "medium", "state": state,
                             "evidence": "GET /integrations/status",
                             "next_action": "Complete server-side configuration, then run an authorized health probe."})

    provider_rows = provider_status.get("providers", [])
    for provider in provider_rows:
        state = provider.get("state", "unknown")
        if state not in {"connected", "healthy", "ready"}:
            findings.append({"id": "provider:" + str(provider.get("id", provider.get("name", "unknown"))),
                             "severity": "high", "state": state,
                             "evidence": "GET /ai/providers/status",
                             "next_action": "Configure an approved server-side identity/profile and verify a bounded inference call."})

    if not runtime_status.get("supervisor_running"):
        findings.append({"id": "agent-supervisor", "severity": "high", "state": "stopped",
                         "evidence": "GET /workspace/runtime",
                         "next_action": "Check VAIXLNS_AGENT_RUNTIME_ENABLED and process lifecycle."})
    if not agents:
        findings.append({"id": "agent-catalog", "severity": "high", "state": "empty",
                         "evidence": "GET /workspace/agents",
                         "next_action": "Register the bounded default agents."})

    counts = workspace_overview.get("counts", {})
    if counts.get("sources", 0) > counts.get("indexed_sources", 0):
        findings.append({"id": "knowledge-index", "severity": "medium", "state": "index_incomplete",
                         "evidence": "GET /workspace/overview",
                         "next_action": "Rebuild the local workspace index."})

    counts_by_severity = {level: sum(1 for item in findings if item["severity"] == level)
                          for level in ("critical", "high", "medium", "low")}
    return {
        "authority": "VAIXLNS",
        "audit_version": "1.0.0",
        "status": "gaps_detected" if findings else "no_observed_gaps",
        "claim_boundary": "Declared capability is not proof of implementation, connection, or verification.",
        "summary": {
            "capability_count": len(capability_rows),
            "capabilities_live_verified": sum(1 for item in capability_rows if item["verified_live"]),
            "connector_count": len(connector_rows),
            "provider_count": len(provider_rows),
            "agent_count": len(agents),
            "findings": len(findings),
            "by_severity": counts_by_severity,
        },
        "capabilities": capability_rows,
        "connectors": connector_rows,
        "providers": provider_rows,
        "runtime": runtime_status,
        "workspace": workspace_overview,
        "findings": findings,
        "evidence": {
            "platform_registry_sha256": platform_hash,
            "integration_registry_sha256": integrations_hash,
            "platform_registry_state": (platform or {}).get("state", "unavailable"),
            "integration_registry_state": (integrations or {}).get("registry_state", "unavailable"),
        },
        "blocked_until_explicit_authority": [
            "External provider account linking or credential changes",
            "Production deployment, publishing, domain changes, or secret writes",
            "Repository commits, pushes, merges, or canonical promotion",
            "Executing imported or generated source code",
        ],
    }


def complete_safe_gaps(workspace: Any, agents: list[dict[str, Any]], session_id: str | None = None) -> dict[str, Any]:
    """Run only reversible local maintenance and bounded read-only analysis."""
    completed: list[dict[str, Any]] = []
    blocked = [
        {"action": "connect_external_providers", "reason": "Requires account authorization and server-side identity."},
        {"action": "deploy_or_publish", "reason": "External release requires explicit approval."},
        {"action": "modify_canonical_source", "reason": "Requires reviewed evidence and authority."},
    ]
    try:
        result = workspace.rebuild_index(extra_roots=[])
        completed.append({"action": "rebuild_local_knowledge_index", "status": "completed", "result": result})
    except Exception as exc:
        completed.append({"action": "rebuild_local_knowledge_index", "status": "failed",
                          "error": type(exc).__name__})

    if any(agent.get("id") == "architecture_analyst" for agent in agents):
        try:
            result = workspace.run_agent(
                "architecture_analyst",
                "Audit VAIXLNS integration gaps using indexed repository evidence. "
                "Identify missing adapters, tests, configuration and proof boundaries. "
                "Do not modify files, connect providers, execute code, or publish anything.",
                session_id,
            )
            completed.append({"action": "bounded_architecture_gap_analysis",
                              "status": result.get("status", "completed"), "result": result})
        except Exception as exc:
            completed.append({"action": "bounded_architecture_gap_analysis", "status": "failed",
                              "error": type(exc).__name__})
    else:
        completed.append({"action": "bounded_architecture_gap_analysis",
                          "status": "blocked", "reason": "architecture_analyst is not registered."})

    return {
        "mode": "safe_local_autocomplete",
        "completed": completed,
        "blocked_pending_authority": blocked,
        "note": "Only local index maintenance and deterministic read-only analysis are automated. External integrations are not fabricated or silently enabled.",
    }
