# VAIXLNS Server Federation Runtime v1

## Scope

This increment adds a server-side node registry to the existing VAIXLNS runtime. It is a first, deliberately narrow federation slice: enroll nodes, authenticate their heartbeats, observe connectivity, and revoke node credentials.

It does **not** claim that Windows, Linux, macOS, cloud instances, containers, or edge devices are already connected. Each node must run a compatible agent and be explicitly enrolled.

## API

All endpoints are served by the existing FastAPI application:

- `POST /federation/nodes/enroll` — administrator-authenticated enrollment; returns a per-node bearer token once.
- `POST /federation/nodes/{node_id}/heartbeat` — node-authenticated heartbeat.
- `GET /federation/nodes` — administrator-authenticated inventory.
- `POST /federation/nodes/{node_id}/revoke` — administrator-authenticated credential revocation.

The registry uses a dedicated SQLite database beside the configured runtime database. Only SHA-256 token hashes are persisted. Heartbeats update last-seen time and bounded metadata. A node is reported online for 90 seconds after its last heartbeat.

## Security boundary

- Enrollment, inventory, and revocation require `VAIXLNS_API_TOKEN`.
- Each enrolled node receives a separate random credential; the plaintext token is returned only during enrollment.
- Node credentials are stored as hashes and compared in constant time.
- The API exposes no remote shell, arbitrary command execution, file browsing, or deployment endpoint.
- Node capabilities are descriptive metadata, not execution authority.
- Use HTTPS at the reverse proxy/load balancer; do not expose bearer-token endpoints over plaintext internet connections.
- Keep the runtime API private until TLS, firewall policy, secret storage, backup, and operational monitoring are configured.

## Enrollment example

Send an authenticated JSON request to `POST /federation/nodes/enroll`:

```json
{
  "node_id": "linux-edge-01",
  "display_name": "Linux Edge",
  "operating_system": "Linux",
  "architecture": "x86_64",
  "runtime_version": "0.1.0",
  "capabilities": ["health-report", "metadata-sync"]
}
```

Store the returned `node_token` in the node's secret manager or protected environment. The node then sends `Authorization: Bearer <node_token>` to its heartbeat endpoint. Do not put tokens in source control, logs, or browser code.

## Status

- Implementation: added on branch `feat/server-federation-runtime-v1`.
- Tests: authored; not yet executed in a repository runtime.
- Verification: pending test execution and deployment checks.
- Canonical status: not canonical.
- Remote execution and task scheduling: intentionally not enabled in this increment.
