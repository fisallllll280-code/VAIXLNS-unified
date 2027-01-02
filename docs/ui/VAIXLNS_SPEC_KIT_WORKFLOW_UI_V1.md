# VAIXLNS Spec-Driven Workflow — UI Guide v1

Status: PROPOSED UI SPECIFICATION — not yet implemented in the live dashboard.

## Placement
Add a new read-only panel to `workspace/dashboard.html`, adjacent to the existing Integration Catalog and Tool Library views.

## Screen structure
1. Header: “Spec-Driven Engineering”.
2. Lifecycle rail: Specify → Clarify → Plan → Tasks → Analyze → Implement → Verify → Converge.
3. Feature selector: feature ID, title, branch, status.
4. Artifact viewer: spec.md, plan.md, tasks.md, research.md, checklist files.
5. Traceability view: requirement ID → task IDs → test IDs → evidence references.
6. Gate summary: blockers, unresolved questions, missing evidence, policy decision.
7. Activity timeline: commits and CI runs associated with the feature.

## Status semantics
- PROPOSED: artifact exists but has not been validated.
- IMPLEMENTED: code/artifact change exists.
- TESTED: specified tests ran; show run URL and result.
- VERIFIED: independent acceptance checks passed for the declared scope.
- CANONICAL: only when an authorized VAIXLNS promotion receipt exists.

## Interaction constraints
- Browsing artifacts is read-only.
- No “Run”, “Approve”, “Deploy”, or “Promote” control is shown without a real, authorized backend action.
- Missing API support must be displayed as “not available”, not simulated.
- UI must never infer completion from checkbox state alone.

## Visual direction
Reuse existing dark workspace theme, RTL Arabic support, compact status cards, and the dashboard's existing typography and spacing. Provide an accessible text alternative for every status indicator.
