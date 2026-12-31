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
