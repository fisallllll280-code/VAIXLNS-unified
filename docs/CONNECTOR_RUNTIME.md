# VAIXLNS Connector Runtime

Status: **IMPLEMENTED IN DEVELOPMENT BRANCH; LOCAL EXECUTION NOT YET VERIFIED HERE**.

## Scope

This package adds a dependency-free registry, a fail-closed read-only HTTP/JSON adapter, a metadata CLI, and contract/security regression tests. It is intentionally not a generic MCP proxy.

## Run locally

```bash
python -m integrations.connector_runtime.cli validate
python -m integrations.connector_runtime.cli list
python -m unittest discover -s tests -p "test_connector_runtime.py" -v
```

The registry is `integrations/connector-registry.json`. The initial VAIXLNS API connector is disabled by default. To enable it in a controlled local environment, set `VAIXLNS_CONNECTOR_BASE_URL` to a loopback URL and provide `VAIXLNS_CONNECTOR_TOKEN` through the process environment if the API requires it. Never commit tokens.

## Security invariants

- Deny by default; connectors are disabled unless explicitly enabled in the manifest.
- Only the `readonly-http-json` adapter is admitted.
- Only GET is supported; write methods are rejected at registry validation.
- Exact path allowlists; no caller-controlled URL construction.
- HTTPS required except for loopback development.
- Host allowlist is checked before the request.
- Redirects are rejected to prevent allowlist bypass.
- Tokens are read from environment variables and never serialized in the registry.
- Bounded timeout and response size; JSON object responses only.
- Error messages omit credentials, response bodies, and exception details.
- Validation and listing do not contact remote services.

## Admission lifecycle for external MCP products

`DISCOVERED → OWNERSHIP_CHECKED → SECURITY_REVIEWED → SANDBOXED → CONTRACT_TESTED → READ_ONLY_ENABLED → GUARDED_WRITE_ELIGIBLE → VERIFIED`

Product Hunt entries remain `DISCOVERED_UNVERIFIED`. They are not active connectors and are not fetched by this runtime. Each future adapter needs a separately reviewed protocol implementation, owner/domain verification, documented scopes, a sandbox, synthetic-data tests, revocation procedure, and audit evidence.

## Not claimed

This package does not connect CodeRabbit, OpenQodex, Polylane, Grafana, Browser Use, or memory services. It does not configure GitHub Secrets, deploy infrastructure, run remote probes, or enable writes. Those require provider-specific verification and explicit authorization.
