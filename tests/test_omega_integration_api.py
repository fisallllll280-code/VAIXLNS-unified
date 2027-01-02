from fastapi.testclient import TestClient

from api.server import create_app


def test_omega_integration_studio_status_is_authenticated_read_only(tmp_path, monkeypatch):
    monkeypatch.setenv("VAIXLNS_API_TOKEN", "omega-test-secret")
    with TestClient(create_app(tmp_path / "omega.db", workspace_root=tmp_path)) as client:
        denied = client.get("/workspace/integration-studio/status")
        assert denied.status_code == 401
        response = client.get(
            "/workspace/integration-studio/status",
            headers={"Authorization": "Bearer omega-test-secret"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["execution_mode"] == "plan-only"
        assert data["approval_policy"] == "each"
        assert data["api"]["read_only"] is True
        assert data["api"]["provider_calls_performed"] is False
        assert data["api"]["remote_writes_performed"] is False
        assert data["api"]["execution_authority"] == "none"
        assert "omega-test-secret" not in response.text
