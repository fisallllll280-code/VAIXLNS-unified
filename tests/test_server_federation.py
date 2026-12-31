from __future__ import annotations

import pytest

from infra.server_federation import FederationRegistry, NodeEnroll


def sample(node_id: str = "linux-edge-01") -> NodeEnroll:
    return NodeEnroll(
        node_id=node_id,
        display_name="Linux Edge",
        operating_system="Linux",
        architecture="x86_64",
        runtime_version="0.1.0",
        capabilities=["health-report", "metadata-sync"],
    )


def test_enroll_stores_only_token_hash_and_lists_offline(tmp_path):
    registry = FederationRegistry(tmp_path / "federation.db")
    token = registry.enroll(sample())
    assert len(token) > 30
    assert registry.authenticate("linux-edge-01", token)
    assert not registry.authenticate("linux-edge-01", "wrong")
    node = registry.list_nodes()[0]
    assert node["connectivity"] == "offline"
    assert node["execution_enabled"] is False
    assert "token" not in node


def test_duplicate_node_id_is_rejected(tmp_path):
    registry = FederationRegistry(tmp_path / "federation.db")
    registry.enroll(sample())
    with pytest.raises(ValueError, match="NODE_ID_ALREADY_EXISTS"):
        registry.enroll(sample())


def test_heartbeat_marks_node_online_and_updates_metadata(tmp_path):
    registry = FederationRegistry(tmp_path / "federation.db")
    token = registry.enroll(sample())
    assert registry.authenticate("linux-edge-01", token)
    receipt = registry.heartbeat("linux-edge-01", "healthy", "0.2.0", ["health-report"])
    assert receipt["accepted"] is True
    node = registry.list_nodes()[0]
    assert node["connectivity"] == "online"
    assert node["runtime_version"] == "0.2.0"
    assert node["capabilities"] == ["health-report"]


def test_revoke_disables_node_authentication(tmp_path):
    registry = FederationRegistry(tmp_path / "federation.db")
    token = registry.enroll(sample())
    assert registry.revoke("linux-edge-01")
    assert not registry.authenticate("linux-edge-01", token)
    assert registry.list_nodes()[0]["connectivity"] == "revoked"
    assert not registry.revoke("linux-edge-01")
