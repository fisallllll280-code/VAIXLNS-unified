# VAIXLNS Multi-Server Federation Gateway V1

## Status

**IMPLEMENTED ON BRANCH / NOT YET TESTED OR DEPLOYED.** This slice adds a
multi-server inventory and health-only probe boundary. It does not claim that
any remote host is connected or that remote workloads are executing.

## Topology

`Client / UI / Agent` → `VAIXLNS API Gateway` → `ServerFederation` →
registered server health endpoints.

The manifest supports separate server roles for control, core runtime, model
gateway, agent runtime, tool gateway, repository gateway, and federation nodes.
Each node receives its own URL, token, enable flag, health path, and timeout
through environment variables. No endpoint URL or secret is committed.

## Configuration

For each manifest entry with prefix `PREFIX`, configure:

- `PREFIX_ENABLED=true`
- `PREFIX_URL=https://your-host`
- `PREFIX_TOKEN=secret-in-server-environment`
- optional `PREFIX_HEALTH_PATH=/health`
- optional `PREFIX_TIMEOUT=5`

Start with loopback/private networking or a trusted HTTPS network. Use a
reverse proxy, TLS, firewall allowlists, and workload identity where available.
Do not expose the API publicly without authentication and network controls.

## API

- `GET /federation/servers` — sanitized inventory; no secret or URL values.
- `POST /federation/servers/probe` — authenticated health-only probe of every
  configured server.
- Existing `POST /federation/probe` remains for backward compatibility.

## Safety and semantics

- Probes use GET health paths only.
- No remote shell, arbitrary command execution, package installation, model
  activation, or deployment is introduced by this change.
- Health success means only that the configured health endpoint responded.
  It does not prove service readiness, compatibility, authorization, or
  permission to execute work.
- All remote execution remains disabled until a separate per-capability
  contract, approval gate, workload identity, audit trail, and tests exist.
- Unconfigured nodes remain visible as `configuration_missing` or `disabled`.
  They must not be presented as connected.

## Verification

Run `python -m unittest tests.test_server_federation -v` and the repository's
full test suite. A passing unit test validates manifest parsing and sanitized
inventory only; a real connection requires operator-supplied environment
configuration and a successful probe against each intended server.
