from fastapi.testclient import TestClient

from api.server import create_app


def test_health_and_events_are_durable(tmp_path, monkeypatch):
    monkeypatch.setenv("VAIXLNS_API_TOKEN", "test-secret")
    auth = {"Authorization": "Bearer test-secret"}
    with TestClient(create_app(tmp_path / "events.db")) as client:
        assert client.get("/health").status_code == 200
        event = {
            "event_id": "api-1",
            "event_type": "TEST",
            "aggregate_id": "agg-1",
            "actor_id": "tester",
            "capability": "test",
            "payload": {"value": 42},
        }
        response = client.post("/events", headers=auth, json=event)
        assert response.status_code == 201
        listed = client.get("/events", headers=auth).json()
        assert listed["integrity"] is True
        assert listed["events"][0]["event_id"] == "api-1"


def test_api_token_guard(monkeypatch, tmp_path):
    monkeypatch.setenv("VAIXLNS_API_TOKEN", "unit-secret")
    from importlib import import_module
    module = import_module("api.server")
    with TestClient(module.create_app(tmp_path / "secure.db")) as client:
        assert client.post(
            "/events",
            json={
                "event_id": "secure-1",
                "event_type": "TEST",
                "aggregate_id": "agg",
                "actor_id": "tester",
                "payload": {},
            },
        ).status_code == 401
        assert client.post(
            "/events",
            headers={"Authorization": "Bearer unit-secret"},
            json={
                "event_id": "secure-1",
                "event_type": "TEST",
                "aggregate_id": "agg",
                "actor_id": "tester",
                "payload": {},
            },
        ).status_code == 201


def test_durable_agent_task_api(tmp_path, monkeypatch):
    import time
    monkeypatch.setenv("VAIXLNS_API_TOKEN", "task-secret")
    auth = {"Authorization": "Bearer task-secret"}
    with TestClient(create_app(tmp_path / "events.db", workspace_root=tmp_path)) as client:
        agents = client.get("/workspace/agents", headers=auth).json()["agents"]
        assert any(agent["id"] == "source_curator" for agent in agents)
        response = client.post("/workspace/tasks", headers=auth, json={
            "agent_id": "source_curator",
            "task": "inspect available indexed sources",
        })
        assert response.status_code == 202
        task_id = response.json()["task"]["id"]
        deadline = time.time() + 3
        status = "queued"
        while time.time() < deadline:
            status = client.get(f"/workspace/tasks/{task_id}", headers=auth).json()["task"]["status"]
            if status == "succeeded":
                break
            time.sleep(0.02)
        assert status == "succeeded"
        runtime = client.get("/workspace/runtime", headers=auth).json()
        assert runtime["handler_mode"] == "bounded_local_workspace_analysis"
        assert runtime["paid_calls_enabled"] is False
        assert runtime["supervisor_running"] is True


def test_integrations_status_is_fail_closed_and_never_exposes_secrets(tmp_path, monkeypatch):
    monkeypatch.delenv("VAIXLNS_API_TOKEN", raising=False)
    monkeypatch.setenv("VAIXLNS_CONNECTOR_TOKEN", "do-not-return-this")
    with TestClient(create_app(tmp_path / "integrations.db")) as client:
        response = client.get("/integrations/status")
        assert response.status_code == 200
        data = response.json()
        assert data["connector_policy"]["default"] == "deny"
        assert data["connector_policy"]["writes_enabled"] is False
        assert data["connector_policy"]["remote_probe_performed"] is False
        assert all(item["state"] == "disabled" for item in data["connectors"])
        assert all(item["state"] == "not_connected" for item in data["providers"])
        assert "do-not-return-this" not in response.text


def test_protected_mutations_fail_closed_without_api_token(tmp_path, monkeypatch):
    monkeypatch.delenv("VAIXLNS_API_TOKEN", raising=False)
    with TestClient(create_app(tmp_path / "no-token.db")) as client:
        assert client.get("/health").status_code == 200
        cases = [
            ("/events", {"event_id":"no-token-1","event_type":"TEST","aggregate_id":"agg","actor_id":"tester","payload":{}}),
            ("/snapshots", {"snapshot_id":"snapshot-no-token","state":{},"lineage":[]}),
            ("/workspace/sessions", {"title":"no-token session"}),
            ("/workspace/tasks", {"agent_id":"source_curator","task":"blocked"}),
            ("/ai/providers/local/probe", {}),
            ("/ai/infer", {"prompt":"blocked"}),
        ]
        for path, payload in cases:
            response = client.post(path, json=payload)
            assert response.status_code == 503, (path, response.status_code, response.text)
            assert response.json()["detail"] == "AUTHENTICATION_NOT_CONFIGURED"
