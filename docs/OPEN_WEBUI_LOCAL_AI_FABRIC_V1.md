# VAIXLNS Local AI Fabric — Open WebUI Integration V1

**Contract:** `VAIXLNS-LOCAL-AI-FABRIC-001`  
**Status:** SANDBOX IMPLEMENTATION — LIVE HOST ACCEPTANCE PENDING — NOT CANONICAL  
**Implementation branch:** `feat/open-webui-local-ai-fabric-v1`

## Purpose

Open WebUI is the local interface. VX Gateway is the only model ingress. The gateway enforces model/tool admission, forwards local inference to Ollama, exposes one read-only GitHub MCP tool, and writes request lifecycle evidence to a persistent hash-linked ledger.

## Runtime components

- `infra/open_webui/docker-compose.yml`: Open WebUI, VX Gateway, and Ollama on a private Compose network; only loopback ports are published.
- `infra/vx_gateway/app.py`: OpenAI-compatible `/v1/models`, `/v1/chat/completions`, upstream Ollama streaming, policy-bound grants, and Streamable HTTP MCP endpoint.
- `config/vx_gateway_policy.v1.json`: default-deny model/tool policy; one Ollama model admitted by environment value; one GitHub read-only tool; cloud fallback disabled.
- `infra/durable_store.py`: SQLite append-only hash-linked event store, verified on gateway startup.
- `infra/open_webui/run-local.ps1`: Windows bootstrap, image digest pinning, model pull, and live acceptance tests.
- `tests/test_vx_gateway_contract.py`: policy, grant, MCP deny, SSE, and ledger contract tests.

## Governed request path

Open WebUI → VX Gateway authentication → default-deny policy → execution-bound short-lived grant → Ollama → approved GitHub read-only tool when requested → response verification → hash-linked audit events → response.

The GitHub MCP endpoint is owned by VX Gateway. When Ollama requests the registered GitHub function, VX Gateway invokes its own Streamable HTTP JSON-RPC `/mcp` endpoint using the same execution ID, validates the short-lived grant, and returns the bounded read-only result to the model. Open WebUI-side plugins, external tool servers, Python Tools, and Functions remain disabled so no parallel tool path can bypass gateway policy.

## Local bootstrap (Windows)

From PowerShell, run:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\infra\open_webui\run-local.ps1
```

The script requires Docker Desktop to be installed and running. It creates a local ignored `.env`, generates unique local secrets, resolves image tags to immutable digests, builds the gateway, starts the three services, pulls the configured Ollama model, and runs live checks. It tests authenticated model listing, MCP initialization/list/call, unknown-tool rejection, streaming inference, Open WebUI-container-to-gateway reachability, ledger restart persistence, tamper detection, Ollama outage behavior, and recovery.

The script does not publish services to the LAN or internet. Open WebUI and the gateway bind to loopback only. Keep the generated `.env` private.

## Cloud fallback

Cloud fallback is implemented as an optional OpenAI-compatible adapter, but is **disabled by default** in `config/vx_gateway_policy.v1.json`. It requires an administrator policy change, explicit per-request consent, public data classification, an HTTPS endpoint, and credentials supplied only through local environment/secret injection. Authentication, scope, and consent failures never trigger fallback. No cloud request is sent under the committed default policy.

## Security and operational limits

- Unknown models, tools, and capabilities are denied.
- Grants are signed, capability-scoped, bound to an execution ID, and expire.
- GitHub access is limited to a single read-only repository and bounded text-file responses. An optional `VX_GITHUB_TOKEN` is supported for private repositories or API rate-limit resilience; keep it only in the ignored local `.env` or an ephemeral CI secret.
- Event records contain hashes and non-secret metadata, not prompt contents or credentials.
- Queue capacity, concurrency, timeouts, retries, and circuit-breaker cooldown are bounded.
- Ollama has no published host port; only the gateway and UI are exposed on loopback.
- Open WebUI plugins, external MCP tool servers, workspace Python Tools, and Functions are disabled; the gateway alone owns the MCP endpoint and invocation path.
- CORS is restricted to the exact loopback UI origin and authentication cookies use SameSite=Lax.
- Images are pinned to resolved immutable digests by the bootstrap script.
- Local inference remains bounded by device memory, compute, model context, and storage. Cloud services remain bounded by their own quotas and costs.

## Verification status

Automated GitHub CI passing does not prove a Docker/Ollama host run. The live acceptance script is the required evidence source for the target machine. Until the script has been run successfully on the intended host, report runtime integration as **NOT_RUN**.

No merge, public deployment, external exposure, or canonical promotion is authorized by this PR.

## Official references

- Open WebUI MCP Streamable HTTP: https://docs.openwebui.com/features/tools/mcp/
- Open WebUI environment configuration: https://docs.openwebui.com/reference/env-configuration/
- Open WebUI hardening: https://docs.openwebui.com/getting-started/advanced-topics/hardening/
- Ollama: https://ollama.com/
