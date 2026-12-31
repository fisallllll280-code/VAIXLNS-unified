# Local Provider Runtime v1

## Scope
- Supports an explicitly configured local OpenAI-compatible endpoint only.
- Restricts destinations to loopback: localhost, 127.0.0.1, or IPv6 loopback.
- Health discovery: GET /v1/models or GET /api/tags.
- Inference: POST /v1/chat/completions.
- Redirects are rejected; timeout and response size are bounded.
- No provider keys, cookies, or browser credentials are read or stored.
- No cloud fallback and no paid calls are enabled.

## Configuration
Set on the VAIXLNS server process:
- VAIXLNS_LOCAL_LLM_BASE_URL=http://127.0.0.1:11434
- VAIXLNS_LOCAL_LLM_MODEL=<installed-local-model-id>

Configuration is not proof of health. Use the explicit probe endpoint.

## API
- GET /ai/providers/status
- POST /ai/providers/local/probe
- POST /ai/infer with {"prompt":"..."}

All probe and inference routes use the configured VAIXLNS API token guard.
