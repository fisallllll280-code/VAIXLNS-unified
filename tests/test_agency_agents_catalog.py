from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.agency_agents_catalog import CatalogValidationError, REGISTRY_PATH, load_and_validate


def test_complete_upstream_catalog_is_pinned_and_validated():
    result = load_and_validate()
    assert result == {
        "status": "VALIDATED_REFERENCE_CATALOG_ONLY",
        "agent_count": 285,
        "division_count": 18,
        "execution_enabled": False,
        "installation_enabled": False,
        "network_enabled": False,
    }


def test_all_agents_remain_disabled_and_unprivileged():
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    assert all(agent["enabled"] is False for agent in registry["agents"])
    assert all(agent["runnable"] is False for agent in registry["agents"])
    assert all(agent["installable_by_vaixlns"] is False for agent in registry["agents"])
    assert all(agent["required_scopes"] == [] for agent in registry["agents"])


def test_validator_rejects_execution_enablement(tmp_path: Path):
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    registry["agents"][0]["runnable"] = True
    altered = tmp_path / "registry.json"
    altered.write_text(json.dumps(registry), encoding="utf-8")
    with pytest.raises(CatalogValidationError, match="AGENT_EXECUTION_MUST_REMAIN_DISABLED"):
        load_and_validate(altered)


def test_validator_rejects_unpinned_source_urls(tmp_path: Path):
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    registry["agents"][0]["source_url"] = "https://github.com/msitarzewski/agency-agents/blob/main/a.md"
    altered = tmp_path / "registry.json"
    altered.write_text(json.dumps(registry), encoding="utf-8")
    with pytest.raises(CatalogValidationError, match="SOURCE_URL_NOT_PINNED"):
        load_and_validate(altered)


def test_validator_rejects_agent_count_drift(tmp_path: Path):
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    registry["counts"]["agent_definition_count"] += 1
    altered = tmp_path / "registry.json"
    altered.write_text(json.dumps(registry), encoding="utf-8")
    with pytest.raises(CatalogValidationError, match="AGENT_COUNT_MISMATCH"):
        load_and_validate(altered)
