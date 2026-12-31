"""Governed OpenAI Responses API adapter.

The adapter accepts only an injected short-lived access-token provider. It does
not read API keys, browser sessions, or credentials from prompts or files.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Protocol


class OpenAIAdapterError(RuntimeError):
    """Safe adapter error that never exposes provider response bodies or tokens."""


class TokenProvider(Protocol):
    """Host-owned source of a short-lived OpenAI API bearer token."""

    def get_access_token(self) -> str: ...


class ResponsesClient(Protocol):
    class responses(Protocol):
        @staticmethod
        def create(**kwargs: Any) -> Any: ...


@dataclass(frozen=True)
class OpenAITextResult:
    provider: str
    model: str
    output_text: str
    request_id: str | None


class OpenAIResponsesAdapter:
    """Call OpenAI Responses using a fresh token supplied by the host runtime.

    `token_provider` is responsible for obtaining/refreshing a token using an
    administrator-configured identity flow (for example WIF). This adapter
    deliberately does not implement or guess provider-specific token exchange.
    """

    def __init__(
        self,
        token_provider: TokenProvider,
        *,
        client_factory: Callable[..., Any] | None = None,
        timeout_seconds: float = 30.0,
    ) -> None:
        if timeout_seconds <= 0 or timeout_seconds > 600:
            raise ValueError("INVALID_TIMEOUT")
        self._token_provider = token_provider
        self._client_factory = client_factory or self._default_client_factory
        self._timeout_seconds = timeout_seconds

    @staticmethod
    def _default_client_factory(**kwargs: Any) -> Any:
        try:
            from openai import OpenAI
        except ImportError as exc:  # pragma: no cover - environment dependent
            raise OpenAIAdapterError("OPENAI_SDK_NOT_INSTALLED") from exc
        return OpenAI(**kwargs)

    def generate_text(self, *, model: str, input_text: str) -> OpenAITextResult:
        if not isinstance(model, str) or not model.strip() or len(model) > 200:
            raise OpenAIAdapterError("INVALID_MODEL")
        if not isinstance(input_text, str) or not input_text.strip() or len(input_text) > 200_000:
            raise OpenAIAdapterError("INVALID_INPUT")

        try:
            access_token = self._token_provider.get_access_token()
        except Exception:
            raise OpenAIAdapterError("IDENTITY_TOKEN_UNAVAILABLE") from None
        if not isinstance(access_token, str) or not access_token.strip():
            raise OpenAIAdapterError("IDENTITY_TOKEN_UNAVAILABLE")

        try:
            # OpenAI accepts WIF-issued short-lived access tokens as bearer
            # credentials. The SDK's api_key parameter supplies that bearer
            # value; the token is held only by this request's client instance.
            client = self._client_factory(
                api_key=access_token,
                max_retries=0,
                timeout=self._timeout_seconds,
            )
            response = client.responses.create(model=model, input=input_text)
            output_text = getattr(response, "output_text", None)
            if not isinstance(output_text, str):
                raise OpenAIAdapterError("INVALID_PROVIDER_RESPONSE")
            request_id = getattr(response, "_request_id", None)
            if request_id is not None and not isinstance(request_id, str):
                request_id = None
            return OpenAITextResult(
                provider="openai-api",
                model=model,
                output_text=output_text,
                request_id=request_id,
            )
        except OpenAIAdapterError:
            raise
        except Exception:
            # Never forward SDK exception text: it may contain sensitive data.
            raise OpenAIAdapterError("OPENAI_REQUEST_FAILED") from None
