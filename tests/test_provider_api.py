from fastapi.testclient import TestClient
from api.server import create_app

def test_local_provider_status_is_explicitly_disabled_without_configuration(tmp_path, monkeypatch):
    monkeypatch.delenv("VAIXLNS_API_TOKEN", raising=False)
    monkeypatch.delenv("VAIXLNS_LOCAL_LLM_BASE_URL", raising=False)
    monkeypatch.delenv("VAIXLNS_LOCAL_LLM_MODEL", raising=False)
    with TestClient(create_app(tmp_path / "events.db")) as client:
        response=client.get("/ai/providers/status")
        assert response.status_code==200
        data=response.json()
        assert data["policy"]["local_only"] is True
        assert data["policy"]["paid_calls_enabled"] is False
        assert data["providers"][0]["state"]=="not_configured"

def test_local_provider_probe_and_inference_fail_closed_when_not_configured(tmp_path, monkeypatch):
    monkeypatch.delenv("VAIXLNS_API_TOKEN", raising=False)
    monkeypatch.delenv("VAIXLNS_LOCAL_LLM_BASE_URL", raising=False)
    monkeypatch.delenv("VAIXLNS_LOCAL_LLM_MODEL", raising=False)
    with TestClient(create_app(tmp_path / "events.db")) as client:
        probe=client.post("/ai/providers/local/probe",json={})
        assert probe.status_code==503
        assert probe.json()["detail"]=="LOCAL_PROVIDER_NOT_CONFIGURED"
        inference=client.post("/ai/infer",json={"prompt":"hello"})
        assert inference.status_code==503
        assert inference.json()["detail"]=="LOCAL_PROVIDER_NOT_CONFIGURED"
