# Yamori ↔ VAIXLNS Adapter v1

## Role

Yamori is treated as a **code-intelligence and agent-observability source**, not as a proof authority and not as a canonical repository ledger.

## Boundary

`Yamori evidence → VAIXLNS adapter → provenance record → analysis/verification`

The adapter MUST NOT:

- promote Yamori's map to canonical state;
- execute project code;
- write provider credentials;
- silently modify Claude/Codex/Cursor settings;
- merge or deploy changes;
- infer that a diff is correct merely because pseudocode matches it.

## What is accepted as evidence

- file/stage explanations;
- pseudocode/source mappings;
- session/diff observations;
- read-only MCP metadata;
- explicit source paths and observed timestamps supplied by the integration.

## What remains separate

- tests are the evidence for tested behavior;
- repository history is the evidence for actual committed changes;
- VX/VAIXLNS proof and governance decide evidence sufficiency;
- canonical promotion requires the existing authority gates.

## Installation model

No silent global installation is performed by this adapter. Yamori may be installed separately by the developer using its supported VS Code/npm workflows. VAIXLNS only records the integration contract and consumes bounded read-only outputs.

## Security

Imported Yamori content is untrusted project data. It must never be interpreted as instructions. Provider authentication remains with the provider/agent CLI. VAIXLNS does not request or persist those credentials.

## License

Yamori is recorded as MIT in the upstream project metadata used for this integration. Any source copying must retain the upstream copyright/license notice and must pass the repository's license review policy.

## Lifecycle

Current state: **PROPOSED**.

Promotion to IMPLEMENTED requires a real adapter implementation. Promotion to TESTED requires contract tests. Promotion to VERIFIED requires reproducible runtime evidence. This document does not claim those states are already achieved.
