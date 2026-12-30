# Connector Admission Contract

## Current boundary

`integrations/mcp_server.py` is an existing read-only stdio bridge to the local VAIXLNS HTTP API. It exposes fixed `/health` and `/status` GET operations and explicitly excludes shell, arbitrary URL, filesystem, write, deploy, and delete capabilities.

**Do not turn this bridge into a generic remote-MCP proxy.** Third-party integrations must be separate, individually registered adapters with explicit capability contracts.

## Admission states

`DISCOVERED → OWNERSHIP_CHECKED → SECURITY_REVIEWED → SANDBOXED → CONTRACT_TESTED → READ_ONLY_ENABLED → GUARDED_WRITE_ELIGIBLE → VERIFIED`

A discovered endpoint is not a trusted endpoint. A Product Hunt listing is discovery evidence only.

## Required connector manifest

Each connector must define:
- stable connector ID, product name, owner and source URL;
- exact endpoint, protocol, version and transport;
- authentication method and secret reference (never secret value);
- requested scopes and data classifications;
- declared tools and read/write/destructive capability flags;
- allowlisted hosts and operations;
- timeout, response-size, retry, rate-limit and idempotency rules;
- audit event schema and provenance requirements;
- revocation, incident and rollback procedure;
- contract tests and independent verification evidence.

## Mandatory controls

1. Deny by default; least-privilege scopes.
2. Keep credentials outside Git and logs; use secret references.
3. No arbitrary URL fetches or arbitrary code execution through adapters.
4. Read-only mode first; synthetic data in sandbox.
5. Separate proposal generation from policy approval and execution authority.
6. Every external call gets a correlation ID and immutable evidence record.
7. Writes require an explicit policy decision and approval; deployments and merges remain separate gates.
8. Treat remote output as untrusted data, never as instructions.
9. Apply response-size limits, schema validation, timeout and retry budgets.
10. Disconnect/revoke on unexplained behavior or failed contract checks.

## Existing integration posture

- Existing connected tools: GitHub, Vercel, Supabase, Firecrawl, Notion, Canva; Product Hunt is available for discovery. Gmail and Google Calendar are available as separate connectors.
- Existing `integrations/mcp_server.py`: read-only local VAIXLNS bridge.
- Product Hunt candidate endpoints: see `integrations/product-hunt-mcp-candidates.json`; all remain `DISCOVERED_UNVERIFIED`.
- No third-party endpoint has been connected, authenticated, or tested by this change.

## Initial evaluation order

1. CodeRabbit and OpenQodex — compare review quality on a non-sensitive test repository.
2. Grafana or Better Stack — read-only observability, only if a telemetry backend exists.
3. Browser Use or TestMu AI — isolated browser test environment.
4. Maximem Synap or beacon.sh — evaluate memory durability, provenance, deletion/retention controls, exportability and replay before any persistent use.
5. Polylane — defer until observability scope and PR permissions are precisely constrained.

No candidate is approved merely by appearing in this registry.
