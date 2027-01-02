# Implementation Plan: Spec Kit + VAIXLNS

Status: PROPOSED — no CLI adapter or runtime integration is claimed by this document.

## Architecture
1. Authoring layer: upstream GitHub Spec Kit commands/templates for constitution, specify, clarify, plan, tasks, analyze, implement, and converge where supported by the pinned release.
2. Artifact layer: versioned feature directory under `specs/<feature-id>/`; shared constitutional rules under `.specify/memory/constitution.md`.
3. Governance layer: VAIXLNS policy engine remains the sole authority for tool execution and side effects.
4. Verification layer: requirement-to-task-to-test-to-evidence traceability.
5. Presentation layer: dashboard workflow guide with explicit status labels and evidence links.

## Integration boundary
- Spec Kit creates and updates proposal artifacts.
- VAIXLNS validates schema, provenance, scope, task links, and authority.
- The agent adapter may prepare patches, but cannot bypass policy or directly promote state.
- Existing `/tools/library/execute` and integration catalog behavior remain unchanged.

## Security
- No tokens or credentials in feature files.
- No automatic network calls or remote probes during spec validation.
- Read-only inspection by default.
- External side effects require per-action authorization.
- Reject unknown lifecycle states and malformed metadata.

## Rollout
1. Documentation and constitution (this change).
2. Contract/schema validation and CI.
3. Dashboard read-only workflow view.
4. Pinned Spec Kit CLI adapter in a sandbox.
5. Agent integrations, one provider at a time, each with contract tests.
6. Independent verification before any promotion.

## Rollback
Remove only the additive workflow adapter/configuration introduced by this feature. Preserve all feature specifications, evidence, and historical records.
