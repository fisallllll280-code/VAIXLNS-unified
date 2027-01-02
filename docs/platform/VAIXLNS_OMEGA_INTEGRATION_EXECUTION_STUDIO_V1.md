# VAIXLNS Ω∞ Integration & Execution Studio v1

## Purpose

A single governed control plane for discovering, evaluating, planning and eventually integrating tools, repositories, model providers, APIs, MCP servers and compute backends. This first increment is deliberately a **read-only planning kernel**. It reuses the existing connector runtime, connector registry, Repository IDE, Project Forge, durable queue, OpenHands readiness adapter and developer toolchain catalog.

## Approved scope

- Scope: all discoverable repositories, tools, providers and integrations.
- Runtime targets: local and cloud.
- Approval: each external action requires its own approval.
- Initial execution mode: `plan-only`.
- Work is isolated to `feature/omega-integration-execution-studio-2027-01-02`, based on the previously audited branch. No changes to `main`, no publication, merge, deployment, purchasing, permission changes or automatic provisioning.

## Reused components

| Component | Existing path | Use |
|---|---|---|
| Connector runtime | `integrations/connector_runtime/` | Strict read-only adapter and registry |
| Connector manifest | `integrations/connector-registry.json` | Allowlisted provider paths and methods |
| Repository IDE | `workspace/ide.html` | Existing user interface; future dashboard wiring |
| Project Forge | `workspace/project_forge.py` | Approval-gated isolated project generation |
| Durable queue | `workspace/agent_runtime.py` | Durable jobs and bounded retry policy |
| OpenHands readiness | `intelligence/openhands_agent_server_adapter.py` | Read-only Agent Server probe |
| Toolchain catalog | `config/dev-studio-toolchain.v1.json` | Existing software/tool inventory |

No second connector framework, agent queue or model gateway is introduced in this increment.

## ARC-X workstreams

1. **Federated Integration & Link Compiler** — inventory providers and repositories, map capabilities/dependencies, detect duplicates, then propose adapter contracts.
2. **Bounded Adaptive Evolution Planner** — turn verified gaps into bounded proposals; never self-approve or modify canonical state.
3. **Universal Model Gateway** — inventory provider protocols and models, enforce explicit provider selection, budgets and no silent paid fallback.
4. **Bounded Self-Provisioning Compute Fabric** — estimate capacity and propose isolated environments; provisioning remains disabled until separately approved.

Additional workstreams cover authorized website cloning, marketplace adapters and weather data/maps.

## Run the planning kernel

From the repository root:

```bash
python -m integration_studio.planner
python -m integration_studio.planner --output artifacts/omega-integration-plan.json
python -m unittest tests.test_omega_integration_studio -v
```

The planner reads only repository JSON manifests. It does not contact providers, read secret values, create cloud resources, run arbitrary commands, or perform external writes.

## Provider status semantics

- GitHub: repository read access was exercised during this repository inspection.
- Etsy: search and listing display were exercised through the connected Etsy app in the conversation; this is not an in-repository Etsy adapter.
- Xweather: no Xweather connector was available in the current tool catalog; credentials and provider entitlement remain unverified.
- Firecrawl, Supabase and Vercel: connected tools are available, but this studio increment has not performed provider-specific live tests.
- OpenHands Agent Server: adapter and readiness endpoint exist; no live endpoint or credentials are configured.

A connector being present in ChatGPT or in a manifest does not imply a running VAIXLNS service. The evidence level must remain explicit.

## Next implementation gates

1. Validate the existing registries and the Ω∞ manifest.
2. Run the planning-kernel contract tests in CI.
3. Add an authenticated read-only status endpoint and dashboard panel.
4. Add provider-specific adapters one by one, each with explicit scopes, per-action approval, negative tests and sanitized evidence.
5. Validate local runtime, then cloud runtime.
6. Perform independent security review before enabling any write-capable workflow.

## Acceptance criteria

- Manifest is valid and fails closed if any safety policy is weakened.
- All four ARC-X workstreams appear in the generated plan with zero execution authority.
- Existing VAIXLNS components are referenced and reused.
- Secrets never appear in the plan or browser UI.
- No external write, provisioning, deployment, purchase, permission change, merge or canonical promotion occurs.
- CI results and commit SHAs are retained as evidence.

## Lifecycle

`DISCOVERED → AUDITED → CONTRACTED → CONNECTED → TESTED → VERIFIED`

This increment is **IMPLEMENTED / PLAN-ONLY**. It is not yet a live unified dashboard, and provider connections are not claimed as verified.


## Read-only provider adapter expansion

The connector registry now includes disabled-by-default adapters for Firecrawl, Supabase, and Vercel. The shared HTTP adapter supports Bearer credentials and narrowly allowlisted apikey / x-api-key headers, exact provider host allowlists (including a bounded *.supabase.co suffix rule), GET-only paths, bounded responses, HTTPS for remote hosts, and redirect blocking. No provider credentials are stored in the repository and no live provider request is made by CI.

Before any live provider probe:
1. Configure the relevant URL and credentials in the server-side secret manager.
2. Keep the connector disabled until its exact probe is approved.
3. Enable only that connector and the approved GET path.
4. Record sanitized response metadata and test result; never persist credential values or raw sensitive payloads.

Current status: Firecrawl, Supabase, and Vercel adapters are registered but disabled; Xweather remains blocked on provider credentials and specialized query-parameter authentication; Etsy has only been exercised through the ChatGPT marketplace connector, not through the VAIXLNS repository runtime.
