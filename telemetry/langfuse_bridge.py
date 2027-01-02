"""Optional, fail-closed Langfuse OTLP exporter configuration.

Only trace metadata should be emitted by callers. Do not attach prompts, source
contents, credentials, personal data, or raw tool arguments to exported spans.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from urllib.parse import urlsplit


class LangfuseConfigurationError(RuntimeError):
    """Safe configuration error without credential or response disclosure."""


@dataclass(frozen=True)
class LangfuseConfig:
    endpoint: str
    headers: dict[str, str] = field(repr=False)


_CONFIGURED = False


def load_langfuse_config(environ: dict[str, str] | None = None) -> LangfuseConfig | None:
    """Return validated configuration, or None when the integration is disabled."""
    env = os.environ if environ is None else environ
    if env.get("VX_LANGFUSE_ENABLED", "").strip().lower() not in {"1", "true", "yes", "on"}:
        return None

    public_key = env.get("LANGFUSE_PUBLIC_KEY", "").strip()
    secret_key = env.get("LANGFUSE_SECRET_KEY", "").strip()
    base_url = env.get("LANGFUSE_BASE_URL", "https://cloud.langfuse.com").strip().rstrip("/")
    if not public_key or not secret_key:
        raise LangfuseConfigurationError("LANGFUSE_CREDENTIALS_REQUIRED")
    if any("\r" in value or "\n" in value for value in (public_key, secret_key, base_url)):
        raise LangfuseConfigurationError("INVALID_LANGFUSE_CONFIGURATION")

    parsed = urlsplit(base_url)
    if (
        not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or parsed.scheme not in {"https", "http"}
    ):
        raise LangfuseConfigurationError("INVALID_LANGFUSE_BASE_URL")
    if parsed.scheme != "https" and parsed.hostname.lower() not in {"localhost", "127.0.0.1", "::1"}:
        raise LangfuseConfigurationError("HTTPS_REQUIRED_FOR_REMOTE_LANGFUSE")

    endpoint = base_url + "/api/public/otel/v1/traces"
    return LangfuseConfig(
        endpoint=endpoint,
        headers={
            "Authorization": "Bearer " + secret_key,
            "langfuse-project-id": public_key,
            "x-langfuse-ingestion-version": "4",
        },
    )


def configure_langfuse_exporter(environ: dict[str, str] | None = None) -> str:
    """Attach the optional OTLP/HTTP exporter to the global OpenTelemetry provider."""
    global _CONFIGURED
    config = load_langfuse_config(environ)
    if config is None:
        return "disabled"
    if _CONFIGURED:
        return "already_configured"

    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
    except ImportError as exc:
        raise LangfuseConfigurationError("OPENTELEMETRY_EXPORTER_DEPENDENCY_MISSING") from exc

    exporter = OTLPSpanExporter(endpoint=config.endpoint, headers=config.headers)
    provider = trace.get_tracer_provider()
    if not hasattr(provider, "add_span_processor"):
        provider = TracerProvider()
        trace.set_tracer_provider(provider)
    provider.add_span_processor(BatchSpanProcessor(exporter))
    _CONFIGURED = True
    return "configured"
