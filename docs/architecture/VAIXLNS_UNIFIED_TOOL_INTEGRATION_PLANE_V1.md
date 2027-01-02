# VAIXLNS Unified Tool Integration Plane — V1

**Contract:** VAIXLNS-UNIFIED-TOOL-INTEGRATION-001  
**Status:** PROPOSED / DISCOVERY CATALOG IMPLEMENTED / RUNTIME ADAPTERS NOT VERIFIED  
**Branch:** `feat/unified-tool-integration-plane-v1`

## Objective

Provide one governed catalog and UI surface for the connected-app tools, repository providers, MCP servers, agent runtimes, research services, design/media tools, and platform integrations referenced by VAIXLNS. This layer composes with the existing ToolLibrary, ConnectorRegistry, provider registry, workspace dashboard, execution gateway, and event ledger. It does not replace them.

## Current implementation boundary

- `config/unified-tool-integration-catalog.v1.json`: normalized discovery inventory and fail-closed policy.
- `integrations/unified_catalog.py`: strict catalog loader, filter and summary API.
- `GET /integrations/catalog`: read-only catalog endpoint.
- `workspace/dashboard.html`: unified integration catalog rendered in the existing integrations screen.
- `tests/test_unified_integration_catalog.py`: schema, coverage, filtering and deny-by-default tests.

## Integration lifecycle

`DISCOVERED → REGISTERED_DISCOVERY_ONLY → CONTRACTED → ADAPTER_IMPLEMENTED → SANDBOX_TESTED → HEALTH_CHECKED → ADMITTED_READ_ONLY → ADMITTED_WITH_APPROVAL`

Promotion is explicit and evidence-based. The current catalog intentionally remains at discovery/registration states. A provider being available as a ChatGPT connector or present in a manifest does not prove the same credential, tenant, permissions, endpoint, or runtime exists inside VAIXLNS.

## Initial inventory

GitHub, Vercel, Supabase, Notion, Gmail, Firecrawl, Product Hunt, MCPJam, Floot, OpenAI Platform, Canva, Descript, TinyFish, Browser, Booking.com, Best Buy, Powerbox, Cloudflare Code Mode, OpenHands, Google Calendar, Microsoft Outlook, Daybreak Defense Factory, Avito.ma, ChatGPT Ads Manager, Consensus, Data, Shop, Automations, Rhythm AI Personality Tuner (29 entries total).

## Security and authority

- Default deny. No unattended execution. No writes in the initial catalog.
- No secrets in source control, manifests, UI logs, or evidence payloads.
- Read-only discovery is not execution permission.
- Browser automation, email sending, purchases, deployments, database mutations, publishing, and account permission changes remain blocked unless a dedicated capability contract and explicit approval exist.
- Tool output is untrusted input; it cannot modify policy or grant authority.
- A successful provider call is not proof that the user task completed. Verify the resulting state independently.
- Every admitted adapter must define identity, capability schema, scopes, timeout, resource limits, retry/idempotency behavior, redaction, audit events, and negative tests.

## Known gaps

1. The current inventory is not a claim that all listed tools are connected to VAIXLNS.
2. MCPJam servers previously showed reachable, but its registry and install records were empty. This is not proof of tool-level authorization.
3. Supabase returned an organization but no projects. Vercel team/project access was denied by the current connector context (403).
4. Powerbox, Cloudflare Code Mode and OpenHands are discovery records only; no adapter or live runtime is claimed.
5. External credentials, OAuth grants, tenant scopes, and local deployment configuration must be supplied through their respective user-controlled setup flows.
6. No deployment, merge, pull request, email, purchase, publication, or remote mutation is part of this change.

## Verification plan

- Unit tests validate catalog schema, unique IDs, fail-closed defaults, filtering, and no automatic admission.
- API tests should verify `GET /integrations/catalog` returns only discovery metadata and does not invoke external providers.
- Adapter-specific contract and sandbox tests are required before any provider is marked operational.
- Health-check evidence must be fresh, scoped, and tied to provider identity and capability version.
