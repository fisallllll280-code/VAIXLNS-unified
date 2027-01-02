# ARC-X Unified Integration Fabric v1

**Status:** INTEGRATION CANDIDATE — CI verification pending  
**Target branch:** `integration/arc-x-unified-fabric-2027-01-02`  
**Authority:** Canonical ARC-X specification remains in the `VAIXLNS` repository. This repository contains runtime projections and adapters only.

## Purpose

Connect four existing engineering capabilities through one governed contract without creating duplicate authorities or claiming unavailable runtime services.

```text
ARC-X EIR Compiler
       |
       v
VX Admission + Tool Fabric
       |
       +---- Evolution Planner (proposal only)
       |
       +---- Model Gateway (provider-scoped)
       |
       +---- Compute Fabric (bounded resources only)
       |
       v
Verification -> Append-only Evidence -> Explicit Authority Gate
```

## Component inventory

| Component | Current repository implementation | Honest status |
|---|---|---|
| Federated Integration & Link Compiler | `arc_x.core`, `arc_x.vx_bridge`, `vx.tool_fabric` | IMPLEMENTED_CANDIDATE; new conformance tests added |
| Bounded Adaptive Evolution Planner | `evolution.architecture_arena`, `evolution.governed_change` | PARTIAL; proposal/evaluation primitives exist, ARC-X evidence intake is not wired |
| Universal Model Gateway | `infra.vx_gateway`, `integrations.provider_runtime`, `integrations.ai_runtime.openai_adapter` | PARTIAL; local inference and OpenAI adapter exist, not a universal multi-provider router |
| Bounded Self-Provisioning Compute Fabric | `operations.resilient_multipath`, boot and health modules | DESIGN_ONLY for provisioning; resilience primitives exist, no resource provisioner is admitted |

Machine-readable source of truth for this inventory: `config/arc_x_unified_fabric.v1.json`.

## Integration boundaries

1. ARC-X compiles source receipts, evidence, claims, and proof obligations into a deterministic EIR. Compilation does not grant authority.
2. VX remains the execution supervisor. Tool calls require a registered contract, health/admission checks, policy approval, and a separately supplied execution gateway.
3. Evolution produces candidate proposals only. It cannot mutate canonical state or execute candidate code.
4. The model gateway uses provider-specific adapters. No provider is considered connected or healthy from configuration alone.
5. Compute resilience is not resource provisioning. Provisioning remains disabled until provider adapters, budgets, quotas, leases, teardown, and sandbox evidence exist.

## Safety and operational policy

- Default deny; read-only initial posture.
- No automatic merge, deployment, external publication, or resource provisioning.
- No secrets or credentials in manifests, logs, evidence, or commits.
- External outputs are untrusted data, never policy instructions.
- Retries are bounded; non-idempotent operations are never blindly replayed.
- Execution success, verification, and canonical approval remain separate states.
- Preserve historical branches and records; no destructive cleanup.

## Verification

The added tests cover deterministic EIR compilation, fail-closed admission, ARC-X-to-VX supervision, and tool-contract routing. GitHub Actions must pass on this exact branch before the candidate can be called tested. A green CI run is necessary but does not establish live provider connectivity or production readiness.

## Remaining work

1. Wire architecture proposals into ARC-X EIR and proof-obligation intake.
2. Add a provider registry and capability-aware routing to the model gateway.
3. Implement a separately sandboxed compute-provider adapter with hard budgets and cleanup receipts.
4. Add independent evidence verification and append-only operation receipts.
5. Run integration tests against controlled test providers; keep live external effects disabled.
