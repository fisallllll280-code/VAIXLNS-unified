import json
from pathlib import Path

from workspace.system_integrator import audit_system, complete_safe_gaps


class FakeWorkspace:
    def __init__(self):
        self.rebuilt = False
        self.agent_called = False

    def rebuild_index(self, extra_roots=None):
        self.rebuilt = True
        return {"indexed": 3}

    def run_agent(self, agent_id, task, session_id=None):
        self.agent_called = True
        return {"status": "completed_local_analysis", "evidence": []}


def test_audit_never_promotes_declared_capabilities_to_live(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "platform-capabilities.registry.json").write_text(json.dumps({
        "state": "proposed",
        "capability_suites": [{"suite_id": "sample", "capabilities": [
            {"id": "sample.read", "state": "specified", "mode": "read"}
        ]}]
    }), encoding="utf-8")
    (tmp_path / "config" / "integrations.registry.json").write_text(json.dumps({
        "registry_state": "experimental", "providers": []
    }), encoding="utf-8")
    result = audit_system(tmp_path, {"connectors": []}, {"providers": []},
                          {"counts": {"sources": 0, "indexed_sources": 0}},
                          {"supervisor_running": True}, [{"id": "architecture_analyst"}])
    assert result["summary"]["capabilities_live_verified"] == 0
    assert result["status"] == "gaps_detected"
    assert result["findings"][0]["state"] == "not_live_verified"


def test_safe_completion_only_runs_local_reversible_actions():
    workspace = FakeWorkspace()
    result = complete_safe_gaps(workspace, [{"id": "architecture_analyst"}])
    assert workspace.rebuilt is True
    assert workspace.agent_called is True
    assert result["mode"] == "safe_local_autocomplete"
    assert len(result["blocked_pending_authority"]) == 3

def test_integrator_api_audit_and_completion_require_auth(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from api.server import create_app

    monkeypatch.setenv("VAIXLNS_API_TOKEN", "integrator-test-secret")
    root = tmp_path / "repo"
    root.mkdir()
    client = TestClient(create_app(tmp_path / "events.db", workspace_root=root))

    assert client.get("/workspace/integrator/audit").status_code == 401
    assert client.post("/workspace/integrator/complete").status_code == 401

    auth = {"Authorization": "Bearer integrator-test-secret"}
    audit = client.get("/workspace/integrator/audit", headers=auth)
    assert audit.status_code == 200
    audit_body = audit.json()
    assert audit_body["authority"] == "VAIXLNS"
    assert "findings" in audit_body
    assert audit_body["summary"]["capabilities_live_verified"] == 0

    completion = client.post("/workspace/integrator/complete", headers=auth, json={})
    assert completion.status_code == 200
    body = completion.json()
    assert body["completion"]["mode"] == "safe_local_autocomplete"
    assert "blocked_pending_authority" in body["completion"]
    assert body["audit"]["authority"] == "VAIXLNS"


def test_integrator_audit_is_read_only_without_auth_when_token_is_unset(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from api.server import create_app

    monkeypatch.delenv("VAIXLNS_API_TOKEN", raising=False)
    root = tmp_path / "repo"
    root.mkdir()
    client = TestClient(create_app(tmp_path / "events.db", workspace_root=root))

    response = client.get("/workspace/integrator/audit")
    assert response.status_code == 200
    assert response.json()["summary"]["capabilities_live_verified"] == 0

