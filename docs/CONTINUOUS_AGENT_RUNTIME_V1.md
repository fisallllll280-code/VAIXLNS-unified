# VAIXLNS Continuous Agent Runtime V1

Status: feature implementation; automated CI and host-level always-on evidence pending.

## Runtime
- SQLite WAL/FULL durability; enqueue commits before HTTP acknowledgement.
- One in-process supervisor claims queued work and calls the existing bounded WorkspaceFabric.run_agent handler.
- Jobs left RUNNING after process termination are returned to QUEUED during queue initialization.
- Retries are bounded; exhausted jobs become FAILED.
- Existing handlers perform deterministic local workspace analysis only. No paid model/API calls or arbitrary agent code execution are enabled.
- Registry presence is not proof of a running worker; runtime status is reported separately.

## Limits
This is a single-process local worker, not a distributed queue or full external agent-framework runtime. Machine-level always-on operation still requires a host supervisor (systemd, Windows Service, or container restart policy), resource limits, backups, network isolation, and live deployment tests.


## Unified integrations surface — implementation update

- `GET /integrations/status` exposes the repository connector registry and AI-provider connectivity manifest to the dashboard.
- The dashboard's **المزودون والتكاملات** view reads these records from the API; it does not invent connection states.
- Connector rows report disabled, missing configuration, or configured-but-not-probed. Provider rows remain `not_connected` until a provider-specific adapter, authentication path, and live contract test are admitted.
- The endpoint never returns credential values and performs no outbound network probe.
- The existing generic connector runtime remains GET-only and deny-by-default. This status surface does not claim that GitHub, Supabase, Vercel, Firecrawl, Product Hunt, Best Buy, Notion, or external model providers are all connected to the VAIXLNS runtime.
