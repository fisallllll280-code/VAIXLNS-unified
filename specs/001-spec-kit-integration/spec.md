# Feature Specification: Governed Spec Kit Workflow in VAIXLNS

- Feature: 001-spec-kit-integration
- Status: PROPOSED
- Target: VAIXLNS-unified
- Scope: specification lifecycle, traceability, and dashboard guidance
- Out of scope: automatic external writes, unattended agent execution, deployment, or replacing VX governance

## User problem
Engineering work can begin before requirements, constraints, evidence obligations, and task dependencies are explicit. VAIXLNS needs a repeatable spec-first workflow that can be used with supported coding agents while preserving its existing authority and proof boundaries.

## Functional requirements
- FR-001: Every feature starts with a uniquely identified specification.
- FR-002: The specification records problem, users, outcomes, scope, non-goals, functional requirements, constraints, and acceptance scenarios.
- FR-003: Clarification records unresolved questions and their disposition; unresolved blocking questions prevent implementation.
- FR-004: A plan records architecture, interfaces, data contracts, security boundaries, dependencies, and migration/rollback considerations.
- FR-005: Tasks are atomic, ordered, and traceable to requirement IDs; each task states verification evidence.
- FR-006: Analysis checks consistency between spec, plan, and tasks before implementation.
- FR-007: Implementation remains behind VAIXLNS policy and capability authorization.
- FR-008: Convergence reports requirement coverage, test evidence, unresolved work, and deviations.
- FR-009: The dashboard explains the workflow and shows lifecycle status without implying that a phase ran when no evidence exists.
- FR-010: All artifacts are additive and version-controlled; existing canonical records are not overwritten.

## Non-functional requirements
- NFR-001: Default-deny and fail-closed.
- NFR-002: No secrets in specifications, task files, logs, or repository.
- NFR-003: Stable feature and requirement identifiers.
- NFR-004: Human-readable Markdown and machine-checkable metadata.
- NFR-005: Agent/tool portability; provider-specific syntax stays at the adapter boundary.

## Acceptance scenarios
1. Given a feature with no specification, when implementation is requested, then the workflow reports SPEC_REQUIRED and does not execute.
2. Given blocking clarification questions, when planning is requested, then the workflow reports CLARIFICATION_BLOCKED.
3. Given a task without requirement linkage or verification method, when validating tasks, then it is rejected.
4. Given a tool with capability but no authority, when implementation requests an external side effect, then policy denies it.
5. Given tests with failures or missing evidence, when convergence is requested, then status cannot become VERIFIED.
6. Given complete artifacts and passing scoped checks, when convergence runs, then it emits a traceability report without granting canonical status.

## Compatibility
Spec Kit command names and templates may evolve. Pin and verify the upstream version before enabling a CLI adapter. Do not run destructive initialization against the existing repository.
