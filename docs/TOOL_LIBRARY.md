# Unified Tool Library

The read-only catalog is exposed at `GET /tools/library`, with optional `q`,
`category`, `lifecycle`, and bounded `limit` filters. A single record is
available at `GET /tools/library/{tool_id}`. These read endpoints follow the
API's existing policy: when `VAIXLNS_API_TOKEN` is configured, a bearer token
is required.

The catalog combines the repository inventory, provider integration registry,
and platform capability registry. Repository entries and external capabilities
are discovery records, not executable adapters: they remain `DISCOVERED`,
`runnable: false`, and blocked by default. This catalog does not claim that all
100 repositories have been cloned, inspected internally, connected, or
independently verified.

Only the existing, bounded local tools `repo.search`, `repo.read`,
`repo.sha256`, and `json.inspect` can be invoked through
`POST /tools/library/execute`. That endpoint requires API-token authentication
and reuses the scoped execution gateway. Remote tools, arbitrary shell
commands, writes, deployments, and automatic admission are not enabled.

To inspect the local catalog from a checkout:

```sh
python -m tools.tool_library list
python -m tools.tool_library execute repo.search --args-json '{"query":"VAIXLNS"}'
```

External capability promotion requires provider identity, a reviewed contract,
scope enforcement, sandbox and recovery evidence, independent review, and an
explicit authority receipt; catalog discovery alone never satisfies these
gates.
