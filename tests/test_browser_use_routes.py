import pytest
from fastapi.testclient import TestClient

from api.server import create_app


def test_browser_use_control_center_is_served(tmp_path, monkeypatch):
    monkeypatch.setenv("VAIXLNS_API_TOKEN", "browser-test-secret")
    client = TestClient(create_app(tmp_path / "events.db", workspace_root=tmp_path))
    response = client.get("/browser-use")
    assert response.status_code == 200
    assert "مركز تشغيل Browser Use" in response.text


def test_browser_use_status_requires_auth_when_token_configured(tmp_path, monkeypatch):
    monkeypatch.setenv("VAIXLNS_API_TOKEN", "browser-test-secret")
    client = TestClient(create_app(tmp_path / "events.db", workspace_root=tmp_path))
    assert client.get("/browser-use/api/status").status_code == 401
    response = client.get(
        "/browser-use/api/status",
        headers={"Authorization": "Bearer browser-test-secret"},
    )
    assert response.status_code == 200
    assert response.json()["state"] == "BLOCKED_SANDBOX_REQUIRED"
    assert response.json()["execution_enabled"] is False


def test_browser_use_task_submission_fails_closed_without_worker(tmp_path, monkeypatch):
    monkeypatch.setenv("VAIXLNS_API_TOKEN", "browser-test-secret")
    monkeypatch.delenv("VAIXLNS_BROWSER_WORKER_URL", raising=False)
    monkeypatch.delenv("VAIXLNS_BROWSER_WORKER_TOKEN", raising=False)
    client = TestClient(create_app(tmp_path / "events.db", workspace_root=tmp_path))
    response = client.post(
        "/browser-use/api/tasks",
        headers={"Authorization": "Bearer browser-test-secret"},
        json={"task": "Collect public product titles", "domains": ["example.com"], "max_steps": 8},
    )
    assert response.status_code == 503
    assert response.json()["detail"] == "BROWSER_WORKER_NOT_CONFIGURED"


def test_browser_use_task_submission_requires_auth(tmp_path, monkeypatch):
    monkeypatch.setenv("VAIXLNS_API_TOKEN", "browser-test-secret")
    client = TestClient(create_app(tmp_path / "events.db", workspace_root=tmp_path))
    response = client.post(
        "/browser-use/api/tasks",
        json={"task": "Collect public product titles", "domains": ["example.com"]},
    )
    assert response.status_code == 401
