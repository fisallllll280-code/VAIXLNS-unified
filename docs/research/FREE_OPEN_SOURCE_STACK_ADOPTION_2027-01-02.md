# Free / Open-Source Stack Assessment and Integration

**Record:** VAIXLNS-FREE-OPEN-SOURCE-STACK-2027-01-02  
**Repository:** `VAIXLNS-unified`  
**Base:** `main` (read-only)  
**Working branch:** `audit/free-stack-integration-2027-01-02`  
**State:** Experimental; non-canonical

## Outcome

The existing repository already provides an MCP gateway, a read-only MCP bridge, capability admission, connector runtime, workflow/execution fabric, durable memory, an existing dashboard and IDE, and an OpenTelemetry bridge. The correct approach is selective adoption, not installing six overlapping platforms.

| Candidate | Upstream license evidence | Decision | Reason |
|---|---|---|---|
| MCPHub | Apache-2.0 LICENSE inspected | Do not adopt | Existing VX gateway and MCP server already own this boundary. |
| Activepieces | MIT outside separately licensed EE paths | Defer | Optional visual automation service; current VX workflow and policy fabric already owns orchestration. |
| LangGraph | MIT LICENSE inspected | Do not adopt | Would duplicate VX orchestration and split authority/state. |
| Cognee | Apache-2.0 LICENSE inspected | Defer benchmark | Existing durable memory and provenance should remain authoritative. |
| Langfuse | MIT outside separately licensed EE paths | Implement optional OTLP bridge | Adds observability without replacing VX authority. |
| shadcn-admin | MIT LICENSE inspected | Do not adopt as second UI | Existing dashboard and IDE already exist. |

The exact upstream repositories and license files were inspected through the connected GitHub integration. License inspection is not a full dependency, security, or legal review; transitive dependencies and separately licensed subdirectories still require review before copying or deploying code.

## Implemented in this branch

1. `telemetry/langfuse_bridge.py` validates an explicit enable switch, project credentials, and HTTPS/loopback endpoint policy.
2. The bridge configures an OTLP/HTTP trace exporter only when enabled. Missing optional dependencies fail with a sanitized error.
3. `telemetry/otel_bridge.py` calls the optional setup during `VXTelemetry` initialization.
4. No prompts, source contents, raw tool arguments, or secrets are added by this bridge. Callers must continue to avoid attaching sensitive attributes to spans.
5. `tests/test_langfuse_bridge.py` covers disabled-by-default behavior, missing credentials, URL validation, HTTPS enforcement, and safe representation.
6. `config/free-open-source-stack.registry.json` preserves the candidate decisions and evidence state.

## Configuration

The bridge is off by default. To enable it in a controlled environment, set:

- `VX_LANGFUSE_ENABLED=true`
- `LANGFUSE_PUBLIC_KEY`
- `LANGFUSE_SECRET_KEY`
- `LANGFUSE_BASE_URL` (defaults to the Langfuse EU Cloud endpoint; use the correct region or your own self-hosted URL)

Keep the keys in a deployment secret manager or process environment. Never commit them. The official Langfuse OTLP endpoint is `/api/public/otel/v1/traces`; authentication uses a bearer secret and the project ID header. See [Langfuse OTLP setup](https://langfuse.com/docs/observability/get-started) and [SDK configuration](https://langfuse.com/docs/observability/sdk/overview).

For fully self-hosted use, the application and its database/object-storage dependencies still consume compute and storage. “Open source” does not mean zero infrastructure cost. A hosted free tier, if selected, remains subject to the provider's current limits and terms.

## Not done / not claimed

- No Langfuse account or project was created.
- No API keys were generated, stored, or connected.
- No external endpoint was contacted.
- No Activepieces, Cognee, LangGraph, MCPHub, or shadcn-admin service was installed.
- No dashboard was replaced.
- No production telemetry, live trace, data-retention behavior, or deployment has been verified.
- No merge, release, publication, or canonical promotion occurred.

## Acceptance gates

- Unit/contract tests pass in CI.
- A controlled test trace is delivered to an explicitly configured Langfuse project.
- Sensitive-content redaction is tested with representative fixtures.
- Endpoint TLS, secret handling, retry/flush behavior, and failure isolation are verified.
- The telemetry service can be disabled without changing VX decisions or blocking core execution.
- A separate authority review approves any production enablement.

Until these gates pass, the bridge is **implemented but disabled**, not operational or canonical.
