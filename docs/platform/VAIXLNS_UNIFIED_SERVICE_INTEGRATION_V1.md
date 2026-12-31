# VAIXLNS Unified Service Integration Inventory v1

**State:** SPECIFIED / DISCOVERED. This document and registry inventory do not claim live VAIXLNS runtime connectivity.

## Unified entrypoint

The existing VAIXLNS Deep Chat and control plane remain the user-facing entrypoints. The integration registry is the source inventory for capability policy; this work extends that registry rather than creating a second connector runtime or duplicate project.

## Requested services

| Service | Intended responsibility | Current VAIXLNS runtime state |
|---|---|---|
| GitHub | Repositories, branches, pull requests, workflow evidence | DISCOVERED; session tools may be available separately |
| Vercel | Projects, deployments, logs and preview lifecycle | DISCOVERED; team authorization required for account access |
| Floot | Existing app projects, files, tests and previews | DISCOVERED; account project inventory visible; build actions currently rate-limited |
| Booking.com | Public accommodation, attraction and car search | DISCOVERED; transaction actions approval-gated |
| Gmail | Mail search/read and reviewed drafts | DISCOVERED; sending approval-gated |
| Notion | Knowledge search/read and reviewed updates | DISCOVERED; workspace context available in this session |
| TinyFish | Bounded web research and authorized browser workflows | DISCOVERED; browser profile authorization required per site |
| Product Hunt | Product and MCP discovery, launch preparation | DISCOVERED; publication/submission approval-gated |

## Execution contract

1. Resolve a request into a provider capability and least-privilege scope.
2. Check identity, account scope, capability state, policy and required approval.
3. Execute only through a registered adapter; never infer connectivity from a product name or available chat tool.
4. Persist request, result metadata, provenance, timestamps and content hashes in the VAIXLNS evidence ledger.
5. Run contract and failure/recovery tests; retain failed and partial outcomes.
6. Keep writes disabled by default. Drafts and reversible local work may be prepared; sends, submissions, reservations, publishing, merges, deployments, domain changes and secret changes require separate explicit approval.
7. Promote a provider to CONNECTED or VERIFIED only after live health evidence and contract tests; this inventory does not perform that promotion.

## Cross-platform target

The same provider-neutral capability contract is intended to be consumed by the existing OCI runtime on Windows, macOS, Linux and Kubernetes, with browser/mobile clients using the same authenticated API. Platform-specific credentials remain in each host's secret manager; no credentials belong in this registry, Git, chat messages or client storage.

## Known blockers

- Vercel account scope team_z9fGaq91lpdrjvHeY7F41qBX requires user approval before project/deployment inspection.
- Floot's daily build-action quota is exhausted until 2026-12-31 11:00 UTC; reads and project listing remain available.
- The current VAIXLNS connector registry is an inventory, not a live adapter runtime for all listed services.
- Booking.com transactions, Gmail sends, TinyFish browser submissions and Product Hunt launch submissions remain separately gated.

## Acceptance gates

- Registry schema and policy tests pass.
- Adapter contract tests cover auth failure, timeout, rate limit, malformed response, idempotency and partial failure.
- Live health evidence is attached per provider and account scope.
- Cross-platform OCI build and startup tests pass.
- No secrets are emitted in logs or artifacts.
- No deployment, external submission, merge or canonical promotion occurs without its own approval.
