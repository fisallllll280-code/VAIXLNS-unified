# VAIXLNS Unified Integration Fabric v1

**Status:** PROPOSED / IMPLEMENTATION SCAFFOLD  
**Authority:** Non-canonical; existing runtime and historical contracts are not replaced.  
**Default posture:** read-only discovery. Writes, deployments, external publication and destructive actions require explicit authorization.

## Runtime path

`Intent → Identity → Capability Resolution → Policy Decision → Connector Adapter → External System → Result Normalization → Verification → Append-only Evidence → Response`

Every operation carries operation/correlation IDs, actor and delegated identity, provider/capability/contract version, requested scope, declared side effects, policy decision, idempotency key where retryable, deadline/resource budget, source references, timestamps, hashes, normalized outcome and verification evidence.

Connectors cannot grant themselves authority, change policy, promote canonical state or suppress evidence.

## Lifecycle

| State | Meaning | Required evidence |
|---|---|---|
| DISCOVERED | Provider/capability identified | Source and discovery time |
| CONFIGURED | Adapter and contract declared | Valid config; no repository secrets |
| CONNECTED | Authenticated handshake succeeded | Redacted handshake and identity scope |
| OPERATIONAL | Bounded real operation succeeded | Contract test and observed result |
| VERIFIED | Independent checks passed | Test report, provenance, reproducible evidence |
| CANONICAL | Explicit authority approved inclusion | Promotion receipt and policy reference |
| DEGRADED / REVOKED | Health, identity, policy or evidence invalid | Incident/revocation record |

No state is inferred from a product listing, repository file, login alone or mocked test. CANONICAL is never automatic.

## Adapter contract

Each provider adapter exposes conceptual operations:
- `describe()`: identity, version, capabilities and contract versions.
- `health()`: bounded health/readiness signal.
- `authorize(request, context)`: enforce supplied identity and policy; fail closed.
- `execute(request, context)`: execute one declared capability.
- `normalize(result)`: common result envelope with provenance intact.
- `verify(result, evidence)`: response shape, invariants and side-effect receipt.
- `recover(operation_id)`: operation status and safe recovery options; never blindly repeat non-idempotent writes.

Each capability declares read-only, idempotent-write, non-idempotent-write or externally irreversible behavior.

## Common operation envelope

Requests require schema version, operation/correlation IDs, provider/capability/contract IDs, actor, requested scope, policy context, input, deadline and resource budget. Retryable writes also require an idempotency key.

Results require matching identifiers, status (`succeeded`, `rejected`, `failed`, `unknown`, `pending`), start/completion times, source references, output or structured error, side effects, verification and evidence references.

Secrets and raw credentials must never enter registry files, logs, evidence bundles or pull requests. Use managed OAuth or a deployment secret manager; store references only.

## Shared control plane

- Identity and delegated least-privilege scopes with revocation.
- Deny-by-default policy and explicit approval for sensitive writes.
- Capability-based routing, not UI-specific provider coupling.
- Append-only lifecycle events; replay must never repeat external side effects.
- Evidence provenance: provider, query, source, timestamp, response hash and verification.
- Deadlines, bounded retries, circuit breakers, quotas and degraded mode.
- Health, latency, error classes, quota use and correlation IDs.
- Persistent decisions/evidence references, never secrets or unsupported claims.
- Unified service catalog showing lifecycle, capabilities, health, permissions and evidence.

## Initial provider inventory

The registry is an inventory, not proof of connectivity. GitHub repository access is available through the current connected GitHub integration for repository operations; this does not prove a VAIXLNS runtime adapter exists. Other providers remain DISCOVERED until tested from the target runtime.

Candidates: GitHub, Supabase, Vercel, Floot, Firecrawl, Notion, Product Hunt, Best Buy, OpenAI/model providers and operating-system runtimes.

## Verification suite

1. Schema validation for every provider and operation envelope.
2. Missing/invalid identity and revoked-token tests.
3. Capability escalation and cross-tenant denial tests.
4. Timeout, rate-limit, malformed-response and outage tests.
5. Idempotent retry and duplicate-operation tests.
6. Evidence completeness and secret-redaction tests.
7. Replay test proving external side effects are not repeated.
8. Independent verification of write receipts and resulting state.
9. Recovery test for unknown/pending outcomes.
10. UI/API parity for lifecycle, permissions and health.

A provider reaches VERIFIED only after its adapter-specific suite runs against a controlled environment and evidence is attached. Mock-only success is not operational proof.

## Delivery boundary

This change adds a versioned registry, JSON Schema and integration contract on a feature branch. It does not claim external accounts are connected, secrets configured, runtime adapters implemented, tests executed or deployments completed. Existing PRs and canonical architecture remain untouched. Merge, production deployment and canonical promotion are separate authority decisions.


## 10. OpenHands Agent Canvas — candidate engineering execution plane

OpenHands is registered as a candidate worker platform, not as VAIXLNS's control plane or authority.

Official architecture references:
- Agent Canvas overview: https://docs.openhands.dev/openhands/usage/agent-canvas/overview
- ACP agents: https://docs.openhands.dev/openhands/usage/agent-canvas/acp-agents
- Main repository: https://github.com/OpenHands/OpenHands

Proposed responsibility split:
- **VAIXLNS XV:** classify work, decompose tasks, select a suitable agent and prepare bounded work orders.
- **VAIXLNS VV:** issue capabilities, enforce policy, approve sensitive operations and independently verify outputs.
- **VAIXLNS VX:** own orchestration, operation IDs, deadlines, idempotency, lifecycle and evidence capture.
- **OpenHands Agent Canvas:** optional operator-facing agent workspace and multi-backend control surface.
- **OpenHands Agent Server / SDK:** execute agent conversations, tools and isolated workspaces.
- **ACP:** optional protocol boundary for dispatching external coding-agent CLIs such as Claude Code, Codex, Gemini CLI, Pi and OpenCode.

Required execution path:
`VAIXLNS Work Order → VV Authorization → VX Dispatch → OpenHands Agent Server → Isolated Workspace → Agent Result → Independent Tests/Review → Evidence Ledger → Human/Authority Promotion`

Security and correctness constraints:
1. Treat terminal, filesystem, network and repository-write access as separate capabilities.
2. Run agents in disposable, isolated workspaces by default; do not mount host secrets or unrestricted host directories.
3. Give each task a narrowly scoped repository token and short-lived credentials where supported.
4. Keep secrets in the backend's secret manager; never copy credential payloads into VAIXLNS registry or event evidence.
5. Restrict network egress and command execution; apply CPU, memory, time and spend limits.
6. Require approval before merge, deployment, publication, destructive changes or access to sensitive data.
7. Agent output is a proposal, not proof. Run independent tests, inspect diffs and record provenance before promotion.
8. Replay must never re-run an external command or side effect; recovery must query operation state first.
9. Keep OpenHands automation triggers disabled until webhook identity, deduplication, authorization and audit tests pass.

Integration state remains DISCOVERED. No OpenHands backend has been provisioned or connected to this repository in this change. ACP subscription login or provider credentials may still be required depending on the selected agent and backend; Agent Canvas does not make model usage universally free or remove provider authentication requirements.

First vertical slice to implement after environment authorization: a read-only GitHub issue intake → task decomposition → isolated workspace analysis → proposed patch artifact → independent test report. No automatic merge or deployment.


## 10. OpenHands / Agent Canvas integration assessment

OpenHands is a candidate **coding-agent execution plane**, not the VAIXLNS control plane.

### Responsibility boundary

- VAIXLNS XV: discover, decompose, plan and assign engineering tasks.
- VAIXLNS VV: authorize each capability, scope, workspace and side effect.
- VAIXLNS VX: dispatch approved work to an OpenHands Agent Server adapter.
- OpenHands Agent Canvas: operator-facing control center for agent sessions and backends.
- OpenHands Agent Server / SDK: execute coding-agent sessions and expose the agent API.
- ACP: interoperability boundary for external coding CLIs; it does not unify their model accounts or remove their separate authentication requirements.
- VAIXLNS Evidence Ledger: retain task envelope, agent/backend identity, workspace snapshot, event stream, patch hash, test output, review result and final disposition.

### Proposed execution path

`GitHub Issue / VAIXLNS Task → XV Decomposition → VV Capability Gate → Isolated Workspace → OpenHands Agent Server → OpenHands or ACP Agent → Patch + Test Evidence → Independent VV Review → Human Approval → Merge/Deploy Gate`

The agent must not merge, deploy, publish, access unrelated repositories, or modify secrets by default. Each task receives a bounded workspace, scoped credentials, network policy, resource/time limits and explicit allowed paths. Treat generated code, terminal output and web content as untrusted input. Never mount the host home directory or production credentials into an agent workspace by default.

### Supported ACP agent options documented by OpenHands

Claude Code, Codex, Gemini CLI, Pi and OpenCode are documented ACP options. Availability differs by backend; Pi and OpenCode are documented for local/self-hosted backends, while OpenHands Cloud lists a narrower set. Each external CLI manages its own model/tool/authentication configuration. Subscription login or provider credentials may be required; this is not a universal keyless model gateway.

### Fit and limits

**Good fit:** codebase exploration, issue triage, isolated implementation, test/fix loops, documentation updates, and parallel independent tasks.

**Not delegated:** policy authority, canonical promotion, proof acceptance, production deployment approval, or unrestricted repository administration.

**Language boundary:** OpenHands includes Python SDK/server components and a TypeScript client/API surface. VAIXLNS can integrate through its REST boundary or a TypeScript adapter; this does not make Python the native language of VAIXLNS.

### Evidence status

DISCOVERED only. Official product documentation establishes the described architecture and supported ACP choices, but no OpenHands server has been installed, connected, authenticated, run or security-tested in the VAIXLNS environment. Before OPERATIONAL status, require a sandboxed pilot, API contract tests, credential-isolation tests, network/host isolation checks, event capture, reproducible patch/test evidence and independent review.


## 11. OpenHands read-only vertical slice

A bounded adapter now exists at `intelligence/openhands_agent_server_adapter.py`. Its only operations are `GET /health` and `GET /server_info`; it does not create conversations, access workspaces, invoke a terminal, dispatch ACP agents or trigger automations.

- Adapter entrypoint: `intelligence.openhands_agent_server_adapter:OpenHandsAgentServerAdapter`.
- Configuration: `VX_OPENHANDS_AGENT_SERVER_URL` and optional `VX_OPENHANDS_SESSION_API_KEY`; inject secrets through the runtime secret manager.
- Transport controls: HTTPS required for remote endpoints, loopback-only HTTP for local development, redirects rejected, bounded timeout and response size.
- Test contract: `tests/test_openhands_agent_server_adapter.py`.
- Focused CI workflow: `.github/workflows/openhands-adapter-tests.yml`.
- Console surface: `web/vx-console.html` displays the provider as DISCOVERED and explicitly says no live connection is configured.

The adapter implementation is present in this branch, but no Agent Server endpoint or credential has been supplied. No live health check, authenticated connection, sandbox test, or agent execution is claimed. The registry therefore remains `DISCOVERED` with `verified=false`; the read-only capability is recorded as discovered until the test workflow and a live controlled-environment check produce evidence.

The initial duplicate OpenHands discovery entry is retained under a distinct historical record ID so the active provider ID is unique without erasing the earlier record.


## 12. Unified product platform capability suites

The companion architecture at `docs/platform/UNIFIED_PRODUCT_PLATFORM_V1.md` defines native VAIXLNS studios inspired by four existing product workflows:

- Deploy Studio — Vercel-like project, build, preview, log, domain and release workflows.
- Build Studio — Floot-like specification, application construction, resources, tests and previews.
- Knowledge Studio — Notion-like spaces, pages, databases, relations and controlled sync.
- Discovery Studio — Product Hunt-like product discovery, comparisons, market signals and launch preparation.
- Website Intelligence — authorized capture, offline snapshots and original interface reconstruction.

The machine-readable capability inventory is `config/platform-capabilities.registry.json`; its schema is `schemas/platform-capability.schema.json`. Provider-specific operations are also mapped into the integration registry, but Vercel, Floot, Notion and Product Hunt remain DISCOVERED. Capability definitions are not live adapters.

All suites share VAIXLNS identity, policy, workflow orchestration, project graph, search, secret boundary, approval center, observability and append-only evidence. Providers never become policy authorities. External writes, publishing, domain changes, launches and secret mutations require explicit approval.

The focused workflow now parses both provider/platform registries and runs the OpenHands adapter tests plus platform registry contract tests. A GitHub workflow run is still required before test status can be marked passed.
