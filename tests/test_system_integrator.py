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
