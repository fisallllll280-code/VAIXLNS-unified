# VXA-CI-001 — VAIXLNS Codebase Intelligence

**Version:** 0.1.0  
**Status:** IMPLEMENTED CANDIDATE / TESTS NOT YET EXECUTED  
**Branch:** feat/vxa-ci-001-codebase-intelligence  
**Authority:** Non-canonical; read-only analysis only.

## Objective
Provide a repository-native codebase map combining deterministic structural extraction, later semantic enrichment, navigable knowledge graphs, natural-language search, guided tours, codebase Q&A, and change-impact analysis.

## Existing assets reused
- evolution/architecture_lab.py: capability-gap and causal architecture graph primitives.
- docs/SYSTEM_COMPLETENESS_ENGINEERING_MAP.md: architecture and knowledge graph boundary.
- docs/integration-fabric/INTEGRATION_FABRIC_V1.md: identity, scope, policy, evidence, lifecycle boundaries.

No competing canonical graph store is introduced and existing registries are not replaced.

## First executable vertical slice
Repository Root → Safe File Discovery → Python AST Extraction → Stable Graph IDs → Module/Definition/Import Graph → Fingerprinted JSON Evidence.

Implemented in codebase_intelligence/scanner.py:
- Read-only traversal; no imports or execution of target files.
- Excludes VCS, virtual environments, build outputs, common dependency directories, symlinks, and common secret filenames.
- Enforces file-count and file-size bounds.
- Extracts Python modules, classes, functions, async functions, and import statements.
- Emits DECLARES and IMPORTS edges with source paths and line numbers.
- Sorts graph output and computes a deterministic SHA-256 fingerprint.
- Captures syntax and IO failures as diagnostics without aborting the scan.

## Parser strategy
The initial implementation uses Python's standard-library ast parser. This gives deterministic Python structural facts without a mandatory runtime dependency. Tree-sitter is the planned multi-language parser adapter, to be added behind the same node/edge contract after language grammar availability and package licensing are checked. AST output is not represented as Tree-sitter output.

## Graph contract
Node kinds: module, class, function, import.  
Edge relations: DECLARES, IMPORTS.  
Every node has a stable ID, path, name, line, and optional metadata.  
The fingerprint covers schema version, nodes, edges, and diagnostics.

## Safety and truth boundaries
- No shell execution, code import, network access, LLM calls, or repository writes during scanning.
- No secrets are intentionally read; common secret filenames and excluded directories are skipped.
- This is a first-pass denylist, not a complete secret-detection guarantee. Do not run on sensitive repositories until an allowlist and secret scanner are integrated.
- Structural facts are distinct from semantic interpretations. No inferred business domain or call graph is asserted in v0.1.0.
- Scan output is evidence of the observed source snapshot, not proof of runtime behavior.
- Agent summaries, semantic labels, and impact predictions require source citations and independent verification.
- No automatic merge, deployment, canonical promotion, or external publication.

## Tests
Run: python -m unittest discover -s tests -p 'test_codebase_intelligence.py' -v

Tests cover extraction, deterministic fingerprints, read-only behavior, excluded paths, syntax-error resilience, and input limits. They are authored but have not yet been executed in this environment.

## Next increments
1. Execute focused tests in CI and attach run evidence.
2. Add Tree-sitter adapters for JavaScript/TypeScript, Rust, Go, and Java.
3. Resolve imports to repository-local modules and construct cross-file dependency edges.
4. Add incremental rescanning keyed by content hash.
5. Add semantic agent enrichment with citations and model/provider policy.
6. Add graph API/UI, semantic search, guided tours, codebase chat, and diff-impact views.
7. Add independent graph consistency and secret-redaction verification.

## Acceptance status
| Gate | State |
|---|---|
| Read-only Python scanner | IMPLEMENTED |
| Deterministic graph/fingerprint | IMPLEMENTED |
| Unit tests authored | IMPLEMENTED |
| Unit tests executed | NOT RUN |
| Tree-sitter multi-language | PROPOSED |
| Semantic agents | PROPOSED |
| Interactive dashboard | PROPOSED |
| Independent verification | NOT RUN |
| Canonical adoption | NOT AUTHORIZED |
