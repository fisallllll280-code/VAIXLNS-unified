"""Mock-only tests for the OpenAI Responses adapter; no network or credentials."""
from types import SimpleNamespace

import pytest

from integrations.ai_runtime.openai_adapter import (
    OpenAIAdapterError,
    OpenAIResponsesAdapter,
)


class FakeTokenProvider:
    def __init__(self, token="short-lived-test-token"):
        self.token = token
        self.calls = 0

    def get_access_token(self):
        self.calls += 1
        return self.token


class FakeResponses:
    def __init__(self, response=None, error=None):
        self.response = response or SimpleNamespace(
            output_text="mock response", _request_id="req_mock_123"
        )
        self.error = error
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return self.response


class FakeClient:
    def __init__(self, responses):
        self.responses = responses


def test_success_uses_injected_short_lived_token_and_normalizes_response():
    tokens = FakeTokenProvider()
    responses = FakeResponses()
    factory_calls = []

    def factory(**kwargs):
        factory_calls.append(kwargs)
        return FakeClient(responses)

    adapter = OpenAIResponsesAdapter(tokens, client_factory=factory)
    result = adapter.generate_text(model="gpt-test-model", input_text="Hello")

    assert result.provider == "openai-api"
    assert result.output_text == "mock response"
    assert result.request_id == "req_mock_123"
    assert tokens.calls == 1
    assert factory_calls == [{
        "api_key": "short-lived-test-token", "max_retries": 0, "timeout": 30.0
    }]
    assert responses.calls == [{"model": "gpt-test-model", "input": "Hello"}]


def test_missing_identity_token_fails_closed():
    adapter = OpenAIResponsesAdapter(FakeTokenProvider(token=""), client_factory=lambda **_: None)
    with pytest.raises(OpenAIAdapterError, match="IDENTITY_TOKEN_UNAVAILABLE"):
        adapter.generate_text(model="gpt-test-model", input_text="Hello")


def test_identity_provider_exception_is_redacted():
    class BrokenProvider:
        def get_access_token(self):
            raise RuntimeError("secret-token-must-not-leak")

    adapter = OpenAIResponsesAdapter(BrokenProvider(), client_factory=lambda **_: None)
    with pytest.raises(OpenAIAdapterError, match="IDENTITY_TOKEN_UNAVAILABLE") as error:
        adapter.generate_text(model="gpt-test-model", input_text="Hello")
    assert "secret-token" not in str(error.value)


def test_provider_exception_is_redacted():
    responses = FakeResponses(error=RuntimeError("sensitive-provider-payload"))
    adapter = OpenAIResponsesAdapter(
        FakeTokenProvider(), client_factory=lambda **_: FakeClient(responses)
    )
    with pytest.raises(OpenAIAdapterError, match="OPENAI_REQUEST_FAILED") as error:
        adapter.generate_text(model="gpt-test-model", input_text="Hello")
    assert "sensitive-provider" not in str(error.value)


def test_invalid_inputs_are_rejected_before_token_acquisition():
    tokens = FakeTokenProvider()
    adapter = OpenAIResponsesAdapter(tokens, client_factory=lambda **_: None)
    with pytest.raises(OpenAIAdapterError, match="INVALID_INPUT"):
        adapter.generate_text(model="gpt-test-model", input_text=" ")
    assert tokens.calls == 0


def test_timeout_is_bounded():
    with pytest.raises(ValueError, match="INVALID_TIMEOUT"):
        OpenAIResponsesAdapter(FakeTokenProvider(), timeout_seconds=0)
