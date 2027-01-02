# VAIXLNS — Autonomous Engineering Factory Reference Model
**Artifact:** VXA-EF-001  
**Version:** 0.1.0  
**Status:** PROPOSED / RESEARCH DESIGN — NOT IMPLEMENTED OR VERIFIED  
**Target:** `VAIXLNS-unified`  
**Branch:** `research/prometheus-engineering-model-001`

## 1. Purpose

Record a governed engineering-factory reference model inspired by the broader direction of AI-assisted engineering systems such as the publicly discussed Prometheus effort. This is an architectural study, not a claim of partnership, access to Prometheus technology, or replication of its internal implementation.

The objective is to connect discovery, design, implementation, simulation, independent verification, and controlled promotion using the existing VAIXLNS foundations. This document adds a proposal; it does not replace existing architecture, contracts, registries, or canonical artifacts.

## 2. Design principles

1. **No readiness without evidence.** A generated artifact is a candidate until independently checked.
2. **Separate roles.** Generation, execution, verification, and authorization must not collapse into one agent or trust boundary.
3. **Capability is not authority.** An agent may propose or execute only within an explicit capability envelope; promotion authority remains external to the agent.
4. **Isolate mutation.** Code and design experiments run in disposable workspaces or worktrees, never directly on protected branches.
5. **Preserve history.** Record task inputs, model/provider/version, tool calls, artifacts, test results, reviewer findings, policy decisions, and provenance in an append-only evidence trail.
6. **Fail closed.** Missing identity, policy, isolation, evidence, or verifier results block execution or promotion.
7. **No single-model dependency.** Routing is policy-driven and provider-neutral; model selection is replaceable and measured.
8. **Unknown remains unknown.** Simulations and tests support bounded claims; they do not prove universal correctness or exhaustive risk coverage.

## 3. Fit with existing VAIXLNS components

This proposal composes existing concepts rather than introducing a parallel runtime:

| Factory capability | Existing VAIXLNS surface to reuse | Proposed responsibility |
|---|---|---|
| Intake and task decomposition | Intelligence Gateway / Meta-Cognitive Router | Convert an approved objective into bounded work packages |
| Repository and domain discovery | Discovery, Knowledge, Evidence | Map dependencies, contracts, constraints, and unknowns |
| Design and alternatives | Minds / Planning / Innovation Engine | Produce alternatives with assumptions and trade-offs |
| Execution | VX Runtime, capability fabric, workers | Run approved steps in isolated environments |
| Simulation | Existing isolated math/physics/engineering solver bridge; V-CCE / OPT where applicable | Evaluate models and scenarios within declared validity bounds |
| Verification | VV / CVL / Proof layer / replay | Independently check contracts, tests, invariants, and reproducibility |
| Governance | Sovereign Constitution, policy engine, authority boundary | Allow, deny, constrain, or require human approval |
| Continuity | Event Ledger, evidence/provenance, knowledge system | Preserve complete traceability and support replay |
| Evolution | Evolution Engine / opportunity discovery | Propose improvements from verified outcomes, never self-promote |

Names in this table are integration targets, not assertions that every referenced component is production-ready.

## 4. Proposed factory workflow

```text
INTENT
  -> INTAKE & SCOPE
  -> DISCOVERY / DEPENDENCY MAP
  -> DESIGN ALTERNATIVES
  -> CONTRACT & RISK REVIEW
  -> AUTHORITY GATE
  -> ISOLATED EXECUTION
  -> SIMULATION / TESTING
  -> INDEPENDENT VERIFICATION
  -> EVIDENCE PACKAGE
  -> PROMOTION PROPOSAL
  -> AUTHORITY DECISION
  -> CANONICAL STATE (only if separately authorized)
```

Every transition emits a structured event. A failed gate returns the work to a prior stage or marks it blocked; it must not silently advance.

### 4.1 Agent roles

- **Coordinator:** owns the task graph and state transitions; does not grant its own permissions.
- **Discovery agent:** reads allowed sources and produces a dependency map with citations/provenance.
- **Architect agent:** proposes designs, interfaces, and alternatives.
- **Builder agent:** edits only its assigned isolated workspace.
- **Simulation agent:** runs declared simulations and records assumptions, seeds, versions, and limits.
- **Verifier agent:** independently reviews diffs and executes required tests; must not rely solely on the builder's self-report.
- **Evidence curator:** checks completeness and links artifacts to their originating task and commit.
- **Authority controller:** enforces policy and records approval/denial. This is not an LLM role.

Agent count and model choice are workload-dependent. Multiple agents sharing the same model, prompt, tools, or assumptions are not automatically independent reviewers.

## 5. Task and evidence contracts

A future implementation should define versioned schemas before enabling runtime execution.

### Task envelope (illustrative fields)

- `task_id`, `parent_task_id`, `objective`, `scope`
- `repository`, `base_ref`, `workspace_id`
- `allowed_paths`, `denied_paths`, `allowed_tools`
- `risk_class`, `required_approvals`, `resource_budget`
- `acceptance_criteria`, `required_tests`
- `model_policy`, `data_policy`, `network_policy`
- `created_at`, `actor_identity`, `correlation_id`

### Evidence package (illustrative fields)

- task and parent identifiers
- immutable input and output digests
- source/provenance references
- branch, commit, and changed-file manifest
- model/provider/version and routing rationale
- tool-call and execution event references
- test/simulation commands, environment, seeds, exit status, and logs
- independent verifier identity and findings
- unresolved risks, limitations, and unknowns
- policy decision and promotion receipt, if any

Evidence must distinguish **not run**, **failed**, **passed**, and **not applicable**. A missing result is never equivalent to a pass.

## 6. Model routing and cost controls

A provider-neutral router may assign:
- low-cost models to bounded classification, indexing, and straightforward discovery;
- stronger reasoning models to architecture trade-offs and difficult debugging;
- separate reviewer models or deterministic tools to challenge implementation claims.

Routing decisions should consider capability, latency, cost, context limits, privacy/data residency, and measured task performance. Do not hard-code a vendor-specific advisor flag as a foundational dependency. Record actual model use and cost where providers expose reliable usage data.

A model's confidence or approval language is not evidence. Verification requires executable checks, independent analysis, or other admissible evidence appropriate to the claim.

## 7. Safety and authority boundaries

- No direct writes to `main` or canonical registries from autonomous agents.
- No merge, deployment, publication, external messaging, credential creation, or permission changes without explicit authorization.
- Secrets are not placed in prompts, task logs, or evidence artifacts.
- Network access is denied by default and allowlisted per task.
- Worktree/container isolation must be verified before code execution.
- Destructive operations, dependency upgrades, migrations, and external side effects require separate policy gates.
- A verifier cannot authorize its own findings; an executor cannot mark its own work canonical.
- Any policy, dependency, or scope change can invalidate prior assurance and trigger re-verification.

## 8. Acceptance gates for a future implementation

The design must not be marked IMPLEMENTED until code and tests exist. At minimum, implementation acceptance requires:

1. Schema validation rejects missing identity, scope, and acceptance criteria.
2. Policy tests prove deny-by-default for unapproved tools, paths, network, and side effects.
3. Workspace tests prove an agent cannot write outside its assigned worktree.
4. Event tests prove each state transition and tool execution is recorded with correlation and provenance.
5. Replay tests reconstruct the same task state from the event history.
6. A builder/verifier separation test proves the verifier receives the diff and evidence independently.
7. Adversarial tests cover prompt injection in repository content, tool output, and external documents.
8. Failure tests cover timeouts, partial writes, worker loss, provider errors, and incomplete evidence.
9. Cost/latency tests compare routing policies on a fixed task suite without assuming cheaper is better.
10. Promotion tests prove that no agent can merge, deploy, or canonicalize without the separate authority receipt.

Required status vocabulary: PROPOSED, IMPLEMENTED, TESTED, VERIFIED, CANONICAL. Status transitions require evidence and authorized actors.

## 9. Phased implementation plan

- **P0 — Inventory:** map existing router, workers, sandbox, solver bridge, ledger, proof, policy, and test contracts. Identify overlap and gaps.
- **P1 — Contracts:** define task, agent capability, workspace, event, evidence, and promotion schemas.
- **P2 — Read-only orchestration:** implement task decomposition and discovery without repository writes.
- **P3 — Isolated builder:** enable branch/worktree-scoped edits behind explicit policy.
- **P4 — Independent verification:** connect deterministic tests, static analysis, replay, and independent review.
- **P5 — Simulation integration:** define domain-specific simulation adapters with validity and uncertainty metadata.
- **P6 — Controlled evolution:** propose improvements from verified evidence; keep canonical promotion authority separate.

Each phase has its own tests and review gate. Do not skip phases based on a successful demo.

## 10. Non-goals and open questions

- This proposal does not assert that Prometheus uses this architecture.
- It does not claim autonomous general engineering has been achieved.
- It does not introduce a second ledger, orchestrator, or canonical registry.
- It does not enable unrestricted self-modification.
- Domain-specific simulation validity, verifier independence, model evaluation datasets, and acceptable autonomy levels remain open design questions.

## 11. Current evidence status

- Repository inspected: `fisallllll280-code/VAIXLNS-unified`, default branch `main`.
- Existing README confirms the project already describes intelligence, execution, governance, simulation, verification, proof, ledger, and evolution surfaces.
- Existing code/contracts were not comprehensively audited in this change.
- This commit adds this design document only.
- No runtime code, schema, tests, workflow, dependency, secret, or permission was changed.
- No tests were run because no executable code was added.
- No PR, merge, deployment, or change to `main` was performed.

**Disposition:** PROPOSED. The next valid step is P0 inventory and gap analysis, not automatic activation.
