# REA Reverse-Engineering Admission — V1

**Status:** DISCOVERED / PROPOSED — NOT INSTALLED, NOT CONNECTED, NOT VERIFIED  
**Target:** VAIXLNS-unified  
**Upstream:** https://github.com/morluto/rea  
**Upstream package:** `rea-agents`  
**Reviewed release:** `7.2.0` (2026-12-17)  
**Reviewed upstream commit:** `ec47190da03da0f7022cb23c2f8bcf3c95c120a9`

## 1. Decision

Admit REA as a candidate local reverse-engineering provider, not as a trusted remote connector and not as a canonical VAIXLNS subsystem.

REA provides a local CLI and MCP server. It is not an HTTP REST connector. Do not route it through the existing read-only HTTP connector runtime and do not create a generic remote-MCP proxy. A future adapter must launch a pinned local REA executable through a narrow process boundary and expose only individually approved REA operations.

## 2. Intended workflow

```text
Authorized Artifact Intake
  -> immutable source identity (origin, owner authorization, size, SHA-256)
  -> format and archive inspection (no execution)
  -> bounded extraction into a fresh isolated workspace
  -> REA static inspection / selected provider analysis
  -> retained Evidence + provider metadata + limitations
  -> claim and dependency extraction
  -> SPEC.md candidate (source-linked, uncertainty-preserving)
  -> independent verification / reproducible tests
  -> VAIXLNS governance decision
  -> explicit promotion or rejection
```

The initial implementation must be read-only with respect to source artifacts and target systems. Analysis outputs are written only to a dedicated run workspace and evidence store. No automatic rebuilding, deployment, network interception, debugger attachment, runtime launch, device interaction, or modification of the analyzed target.

## 3. Capability boundary

### Candidate capabilities (require local verification)

- Static inspection of supported native binaries and application artifacts.
- JavaScript / Electron and selected managed-runtime analysis.
- Archive inventory and extraction for documented supported formats.
- Godot PCK inspection and extraction for supported versions.
- MCP Evidence retrieval and paging where the selected REA tool supports it.

### Explicitly excluded from V1

- DRM, license, authentication, anti-cheat, or access-control circumvention.
- Unauthorized target analysis, exploitation, credential collection, or service disruption.
- Running unknown binaries, scripts, installers, or archive contents.
- Browser, desktop, debugger, process, network-capture, or connected-device operations.
- Reconstructing or publishing proprietary source code, assets, or protected behavior without rights.
- Automatic writes to the source repository, target application, production services, or Vercel.

## 4. Security and isolation requirements

1. Treat every artifact, archive member, extracted file, analysis result, and model-generated claim as untrusted data.
2. Use a disposable VM or OS account for hostile or unknown inputs; REA itself is not a general-purpose sandbox.
3. Pin the package version and verify package provenance before installation.
4. Enforce archive limits: maximum compressed bytes, expanded bytes, member count, nesting depth, path length, and wall-clock time.
5. Reject absolute paths, traversal paths, links and special files unless a separately reviewed extractor explicitly supports them.
6. Never place credentials, API keys, private source, or captured personal data in Evidence or logs.
7. Keep REA MCP on local stdio. Do not expose its optional HTTP transport to a network.
8. Disable all target-execution and network-affecting operations in the V1 policy.
9. Record tool version, provider version, host platform, operation, inputs, output digest, limitations, and exit status.
10. Cleanup only workspaces owned by the run; preserve failed-cleanup evidence for review.

## 5. VAIXLNS evidence contract

Every run must produce a bundle containing:

- `run_id`, mission ID, operator/authority reference, and authorization scope;
- source URI or intake reference, source revision, file size, SHA-256, and custody metadata;
- REA package version, executable digest, MCP tool name, provider/version and host details;
- exact operation arguments after secret redaction;
- Evidence IDs, complete-result references, parent Evidence references, and output digests;
- archive coverage state, extraction counts, skipped members and safety rejections;
- findings with source Evidence references, confidence, assumptions and known unknowns;
- provider errors, timeouts, partial-result markers and unsupported-format notes;
- verification results, test commands, replay inputs and verifier identity;
- cleanup result and retained-workspace reference if cleanup was incomplete.

A summary is never a substitute for its retained parent Evidence. Missing evidence remains UNKNOWN, not PASS.

## 6. Admission state machine

`DISCOVERED -> SOURCE_REVIEWED -> LICENSE_REVIEWED -> THREAT_MODELED -> VERSION_PINNED -> ISOLATED_INSTALL_VERIFIED -> CONTRACT_TESTED -> READ_ONLY_PILOT -> INDEPENDENTLY_VERIFIED -> GOVERNANCE_REVIEW`

No automatic transition to `CANONICAL`, `PRODUCTION`, or `DEPLOYED` is permitted.

## 7. Implementation work packages

| ID | Work | Acceptance evidence | Initial status |
|---|---|---|---|
| REA-001 | Pin upstream release and package digest | Registry record and digest verification | BLOCKED: package digest not yet captured |
| REA-002 | Build isolated local runner contract | allowlisted executable, fixed args, timeout, output cap, no shell interpolation | NOT STARTED |
| REA-003 | Add artifact intake manifest | deterministic SHA-256 and authorization fields | NOT STARTED |
| REA-004 | Add safe archive inspection lane | traversal/link/size/member-count regression tests | NOT STARTED |
| REA-005 | Add REA Evidence normalizer | retained parent IDs, raw/normalized results, limitations | NOT STARTED |
| REA-006 | Add read-only MCP operation allowlist | denied-by-default contract tests | NOT STARTED |
| REA-007 | Add deterministic replay fixture | same inputs yield same normalized bundle digest | NOT STARTED |
| REA-008 | Run authorized synthetic pilot | full logs, Evidence, test results, cleanup proof | NOT STARTED |
| REA-009 | Independent security and license review | signed review record and unresolved-risk list | NOT STARTED |

## 8. Acceptance gates

- No target content is executed during intake, extraction, or static inspection.
- Archive extraction cannot escape its designated workspace.
- Unsupported, encrypted, truncated, or partially covered content is reported explicitly.
- Every finding resolves to retained source Evidence or is marked as an unverified hypothesis.
- Repeated runs on fixed fixtures produce stable source identities and normalized output identities, with provider-specific nondeterminism disclosed.
- Tool/provider failures never become successful empty results.
- V1 cannot write to the source repository, target system, remote service, or deployment platform.
- A human governance decision is required before any expansion beyond read-only static analysis.

## 9. Upstream references reviewed

- Repository and overview: https://github.com/morluto/rea
- Installation and setup: https://github.com/morluto/rea/blob/main/docs/getting-started/installation.md
- Security policy: https://github.com/morluto/rea/blob/main/SECURITY.md
- Responsible-use disclaimer: https://github.com/morluto/rea/blob/main/DISCLAIMER.md
- MCP runtime contracts: https://github.com/morluto/rea/blob/main/docs/reference/mcp-contracts.md
- Archive behavior: https://github.com/morluto/rea/blob/main/docs/tar-archives.md
- Testing lanes: https://github.com/morluto/rea/blob/main/docs/development/testing.md

## 10. Current verification statement

This document records a source review only. It does not claim that REA was downloaded, installed, run, connected, tested locally, or integrated into the VAIXLNS runtime. Those claims require the corresponding machine-generated evidence and an independently reviewable run bundle.
