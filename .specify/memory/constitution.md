# VAIXLNS Constitution — Spec-Driven Engineering

Version: 1.0.0
Status: PROPOSED / branch-only

## 1. Authority and scope
- VAIXLNS governance, policy, and execution contracts remain authoritative.
- Spec Kit is a specification workflow and authoring aid; it is not an authority engine.
- A generated specification, plan, task list, or agent response is untrusted proposal data until validated.

## 2. Required lifecycle
Idea → Specify → Clarify → Plan → Tasks → Analyze → Implement → Verify → Converge → Preserve.

A phase may be repeated. No later phase silently waives an earlier obligation.

## 3. Fail-closed execution
- Default execution mode is proposal/read-only.
- No external write, deployment, message, purchase, permission change, or destructive action without explicit scoped authorization.
- Missing, stale, contradictory, or unverifiable requirements block promotion.
- Provider availability or tool capability does not confer authority.

## 4. Evidence and provenance
Every implementation task must identify its source requirement, expected artifact, verification method, and evidence location.
Tests passing is evidence for the tested scope only; it is not proof of whole-system correctness.

## 5. Change safety
- Work on a feature branch.
- Do not overwrite canonical or historical artifacts.
- Prefer additive, versioned changes with explicit lineage.
- No merge, release, or deployment is implied by implementation completion.

## 6. Quality gates
Before implementation: requirement completeness, ambiguity review, dependency review, risk review, and architecture compatibility.
Before verification: contract tests, focused tests, security checks, and traceability review.
Before convergence: unresolved requirements and failed evidence must be reported, not hidden.

## 7. Status vocabulary
Use PROPOSED, IMPLEMENTED, TESTED, VERIFIED, and CANONICAL accurately.
Only an authorized governance process may assign CANONICAL.
