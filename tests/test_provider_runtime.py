import pytest
from unittest.mock import patch
from integrations.provider_runtime import LocalProvider, ProviderUnavailable

def test_local_provider_is_disabled_without_configuration(monkeypatch):
    monkeypatch.delenv("VAIXLNS_LOCAL_LLM_BASE_URL", raising=False)
    monkeypatch.delenv("VAIXLNS_LOCAL_LLM_MODEL", raising=False)
    status=LocalProvider().status()
    assert status["state"]=="not_configured" and status["paid_calls_enabled"] is False
    assert status["automatic_fallback"] is False

@pytest.mark.parametrize("url",["https://example.com","http://192.168.1.20:11434",
 "http://user:pass@127.0.0.1:11434","http://127.0.0.1:11434?token=secret"])
def test_local_provider_rejects_non_loopback_or_credential_urls(url):
    with pytest.raises(ProviderUnavailable): LocalProvider(base_url=url)._validated_base()

def test_local_provider_accepts_loopback_only():
    assert LocalProvider(base_url="http://127.0.0.1:11434")._validated_base()=="http://127.0.0.1:11434"

def test_inference_uses_local_openai_compatible_contract():
    provider=LocalProvider(base_url="http://127.0.0.1:11434",model="qwen-local")
    response={"choices":[{"message":{"content":"local answer"}}],"usage":{"total_tokens":5}}
    with patch.object(provider,"_request",return_value=response) as request:
        result=provider.infer("hello")
    assert result["content"]=="local answer" and result["paid_calls"] is False
    assert request.call_args.args[0:2]==("POST","/v1/chat/completions")
    assert request.call_args.args[2]["model"]=="qwen-local"

def test_inference_requires_model():
    with pytest.raises(ProviderUnavailable,match="LOCAL_MODEL_NOT_CONFIGURED"):
        LocalProvider(base_url="http://127.0.0.1:11434").infer("hello")

def test_local_provider_accepts_explicitly_allowlisted_compose_service(monkeypatch):
    monkeypatch.setenv("VAIXLNS_LOCAL_LLM_ALLOWED_HOSTS", "ollama")
    provider=LocalProvider(base_url="http://ollama:11434",model="local-model")
    assert provider._validated_base()=="http://ollama:11434"
