# VAIXLNS Continuous Capacity & Connected Tools Fabric

**Contract:** `VAIXLNS-CONTINUOUS-CAPACITY-FABRIC-001`  
**Status:** SANDBOX CAPACITY DESIGN / ONE LOCAL GOVERNED PATH IMPLEMENTED / LIVE HOST ACCEPTANCE PENDING

## Objective

Provide the greatest practical continuity and breadth of AI/tool access by combining local inference, multiple independently admitted providers, queues, budgets, and governed connectors. This is not an assertion of infinite or free capacity: every cloud provider, device, model, connector, and plan has real quotas, costs, concurrency limits, or hardware constraints.

## Target architecture

1. **Open WebUI** — replaceable user interface only.
2. **VX AI Gateway** — single OpenAI-compatible ingress; authenticates callers, resolves tenant and purpose, applies policy, redacts, and records provenance.
3. **Capacity & Routing Controller** — measures live quotas, latency, context limits, health, cost, and concurrency; selects only policy-eligible providers.
4. **Local Inference Pool** — Ollama and other explicitly admitted OpenAI-compatible local runtimes; capacity bounded by available hardware and installed models.
5. **Cloud Provider Adapters** — independently configured adapters for OpenAI, Anthropic, Vertex AI, and Vercel AI Gateway; each requires documented auth, entitlement, budget, and quota checks.
6. **Tool Connector Fabric** — least-privilege adapters for GitHub, Supabase, Vercel, Firecrawl, Notion, Product Hunt, Best Buy, approved mail/calendar systems, and approved browser sessions.
7. **Durable Event Ledger & Queue** — append-only request lifecycle, idempotency, bounded retries, dead-letter handling, cancellation, and deterministic replay.
8. **Evidence & Authority Layer** — tests, source provenance, policy decisions, verification reports, and explicit promotion receipts.

## Capacity continuity (not infinite capacity)

- Prefer local inference when the data classification and model capability allow it.
- Track each provider's quota, rate limits, concurrency, token/context limits, latency, and cost.
- Apply per-tenant and per-provider budgets before dispatch.
- Queue work under backpressure; expose wait estimates and cancellation.
- Retry only transient failures with bounded exponential backoff and jitter.
- Open circuit breakers on repeated provider failures.
- Use another provider only when an explicit routing policy permits the same data classification, capability, region, cost ceiling, and user/admin consent.
- Never route around authentication, entitlement, safety, consent, or exhausted spend limits.
- Do not silently downgrade model quality or move private data to a cloud provider.
- Report when all eligible capacity is exhausted; preserve queued work rather than pretending success.

## Connector integration rules

All integrations begin disabled and read-only. Discover the connected account and scopes before use. Store credentials only in an approved secret manager or provider-managed identity flow. Never paste secrets into prompts, source files, logs, or generated artifacts. Write operations require a separate capability, explicit approval, and an auditable action receipt.

## Initial connector families

| Family | Candidates | Initial admission |
|---|---|---|
| Source control | GitHub | Read-only |
| Data | Supabase | Read-only |
| Deployments | Vercel | Read-only |
| Research | Firecrawl, Product Hunt | Read-only |
| Knowledge | Notion, approved document stores | Read-only |
| Commerce | Best Buy, approved catalogs | Read-only |
| Communications | Gmail, Outlook, calendars | Read-only |
| Browser | Approved browser sessions | Human-approved actions |
| Local models | Ollama, compatible runtimes | Sandbox |
| Cloud models | OpenAI, Anthropic, Vertex AI, Vercel AI Gateway | Disabled pending admin admission |

These are integration targets, not claims that every account is connected or authorized.

## Mandatory gates before runtime admission

- Provider identity, account entitlement, terms, region, and quota verified.
- Per-provider cost/token/concurrency limits enforced.
- Policy-aware routing and no unauthorized fallback tested.
- Tool scopes, tenant isolation, and read/write boundaries tested.
- Secrets redaction, audit integrity, idempotency, retries, queue recovery, and replay tested.
- Offline behavior tested with external network disabled after required artifacts are cached.
- Load tests run against declared hardware and provider quotas.
- Evidence attached to the exact commit and reviewed before promotion.

## Current implementation boundary

The first local slice now routes Open WebUI through the VX OpenAI-compatible gateway to Ollama, with a default-deny model/tool policy, one read-only GitHub MCP connector, signed short-lived execution grants, a durable hash-linked ledger, bounded admission, timeouts, retries, and a circuit breaker. Optional OpenAI-compatible cloud fallback code is present but disabled by default; it requires policy enablement, explicit request consent, public data classification, HTTPS, and locally injected credentials. The PowerShell live-acceptance runner is provided, but it has not been executed on the target host from this environment. Other connector families and multi-provider quota pooling remain design targets, not connected runtime integrations.

## Decision

Use capacity pooling and governed failover to maximize practical availability. Never promise unlimited capacity, unlimited free usage, or universal tool connectivity. The system must return a truthful capacity-exhausted state when no eligible resource remains.

## Open WebUI tool transport and isolation

Prefer external MCP Streamable HTTP or OpenAPI tool servers behind the VX gateway for connector execution. Keep each connector in a separately scoped service identity and network boundary. Avoid importing community Python Tools/Functions into the main Open WebUI process: those execute server-side and may access the process filesystem, environment, database, and network. Keep tool execution disabled in the initial Compose sandbox. When later enabled, require a sandbox, per-tool allowlists, outbound network policy, request timeouts, output-size limits, tenant-scoped credentials, human approval for writes, and immutable action receipts.

Open WebUI's documented extension types distinguish model-callable Tools/MCP/OpenAPI servers from platform-level Pipe/Filter/Action/Event Functions. Use Pipes/Filters only for UI-specific behavior; central authorization, routing, and auditing remain in VX. See the official [Tools documentation](https://docs.openwebui.com/features/tools/) and [Hardening guide](https://docs.openwebui.com/getting-started/advanced-topics/hardening/).
