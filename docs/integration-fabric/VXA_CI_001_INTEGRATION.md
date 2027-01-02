# VXA-CI-001 Integration Contract

**Status:** PROPOSED integration boundary; first Python scanner exists on its feature branch.

## Inputs
- A local repository root explicitly selected by an operator.
- Bounded scan options: maximum files, maximum bytes per file, test inclusion.
- No implicit credentials or provider context.

## Output
- Versioned ScanResult JSON containing nodes, edges, diagnostics, and a content-derived fingerprint.
- No source file contents are copied into the graph.

## Lifecycle
DISCOVERED → SCANNED → STRUCTURALLY_INDEXED → SEMANTICALLY_ENRICHED → VERIFIED

Only the first two transitions are implemented by this vertical slice. Later states require evidence and authorization.

## Required follow-up contracts
- Tree-sitter parser adapter and language/grammar registry.
- Repository-local import resolution.
- Content-addressed incremental graph updates.
- Semantic assertion envelope with source spans, model/provider provenance, confidence, and unknowns.
- Impact analysis envelope bound to base/head commit SHAs.
- UI API for graph exploration and guided tours.

No stage can mutate source files or promote knowledge to canonical state.
