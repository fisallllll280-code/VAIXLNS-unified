# MCP Boundary & GitHub Audit — 2027-01-02

**Record ID:** VAIXLNS-MCP-BOUNDARY-AUDIT-2027-01-02  
**Status:** STATIC_AUDIT_COMPLETE / LIVE_RUNTIME_NOT_VERIFIED  
**Authority:** VAIXLNS governance; this record is an audit artifact, not a canonical promotion.  
**Change policy:** branch-only; no edits to default branches, no merge, no deployment, no credential changes.

## 1. Scope and pinned source state

Read-only inspection was performed against:

- `fisallllll280-code/VAIXLNS-unified`, default branch `main`, inspected revision `fd6ff26a8051c99a0d983ce87146c5ee96a6fa94`.
- `fisallllll280-code/VAIXLNS`, default branch `Vmain`, inspected revision `a2f375b5f187a731accf4cd3e26b901b60e3ca3f`.

Repository metadata, selected source files, workflow definitions, repository trees, PR/issue summaries, and available Actions run evidence were inspected. No local Windows process or deployed MCP endpoint was available to this audit. No MCP server was launched and no provider API was invoked.

## 2. MCP server inventory

### 2.1 VX read-only bridge — VAIXLNS-unified

Source: `integrations/mcp_server.py`; configuration: `.mcp.json`; contract: `docs/integrations/VX_READONLY_MCP_BRIDGE.md`.

- Transport: stdio.
- Protocol surface: JSON-RPC 2.0; declared MCP protocol version `2024-11-05`.
- Tools: `vx.health`, `vx.status`, `vx.capabilities.list`.
- HTTP calls: fixed GET paths `/health` and `/status`; loopback HTTP only, HTTPS required for remote endpoints.
- Bounds: 3-second timeout; 1 MB response limit.
- Explicit exclusions: shell, arbitrary URL, filesystem, writes, deploy, delete.
- Authentication: optional `VAIXLNS_API_TOKEN` forwarded as a bearer token to the local API.
- Tests present: `tests/test_mcp_server.py`.

Assessment: **IMPLEMENTED IN SOURCE / LIVE CONNECTION NOT VERIFIED**. The committed `.mcp.json` registers only this server. Its presence does not prove a host has launched it.

### 2.2 ARC-X read-only MCP — VAIXLNS

Source: `tools/arcx_mcp/server.py`; Windows scripts under `scripts/windows/`; contract: `docs/windows/ARC_X_WINDOWS_MCP_QUICKSTART_V1.md`.

- Transport: stdio using the Python MCP SDK `FastMCP`.
- Tools: `inspect_repository`, `fetch_source`, `classify_claim`.
- Read boundary: configured repository root only; maximum 2,000 inventory paths and 256 KiB per fetched source file.
- Controls: path traversal and symlink escape rejection; sensitive filename denylist; no arbitrary shell, network fetch, writes, GitHub writes, or VX submissions.
- Tests present: `tests/arcx_mcp_contract_tests.py`.
- Runtime setup is explicitly a local Windows prototype and remains unverified until executed on the target machine.

Assessment: **IMPLEMENTED CANDIDATE / LOCAL EXECUTION NOT VERIFIED**.

### 2.3 Model Gateway MCP — VAIXLNS

Source: `tools/model_mcp/server.py`; dependency file: `requirements-model-mcp.txt`; launcher: `scripts/windows/run_model_mcp.ps1`.

- Transport: stdio using the Python MCP SDK `FastMCP`.
- Tools: `list_model_providers`, `invoke_model`.
- Providers declared: OpenAI, Claude, Gemini, Grok, and Mistral.
- Invocation is explicit; provider/model selection is allowlisted; credentials are read from environment variables; prompts and responses are bounded; redirects are rejected.
- It does not expose arbitrary tool execution or claim to perform independent verification.
- `invoke_model` makes outbound provider API requests and may incur provider charges.
- No dedicated model-MCP test file or setup script was found in the inspected repository tree.

Assessment: **IMPLEMENTED IN SOURCE / UNTESTED HERE / EXTERNAL API COST BOUNDARY**. Keep this separate from read-only repository inspection and do not invoke without explicit per-call approval and configured budget controls.

## 3. Cross-server boundary findings

1. The current `.mcp.json` in VAIXLNS-unified registers only `vaixlns-vx-readonly`. ARC-X and Model Gateway are separate server entry points and are not registered in that file.
2. The inspected MCP servers use local stdio transport. No remote Streamable HTTP MCP endpoint, OAuth registration, or live remote host connection was evidenced in the inspected files.
3. A local Windows stdio server is not automatically reachable from ChatGPT cloud sessions. GitHub access through the connected GitHub app is a separate integration path and does not prove MCP connectivity.
4. The connector runtime in VAIXLNS-unified is a separate read-only HTTP/JSON adapter, not a generic MCP proxy. Its initial VAIXLNS connector is disabled by default; validation/listing do not contact remote services.
5. The MCP trust policy states that sensitive operations require approval and provenance. No write-capable MCP tool was found in the three inspected server implementations.

## 4. GitHub Actions boundary finding — HIGH PRIORITY

The actual default branch of `fisallllll280-code/VAIXLNS` is `Vmain`. The current `.github/workflows/arcx-windows-mcp.yml` push trigger names `main`, so pushes to the actual default branch will not trigger this workflow through that push filter.

A more consequential mismatch exists in `.github/workflows/continuous-promotion.yml`:

- It checks out `main` and lists PRs with `--base main`, although the repository default branch is `Vmain`.
- The observed scheduled run on 2027-01-02 (run ID `53238230958`) failed at checkout because GitHub could not fetch `refs/heads/main`.
- The subsequent promotion steps were skipped in that run; no merge occurred in that run.
- The workflow job declares `contents: write` and `pull-requests: write`, requires `VAIXLNS_REPO_ADMIN_TOKEN`, and contains an automatic PR merge command.

**Boundary decision:** Do not repair, enable, dispatch, or otherwise reactivate this scheduled promotion workflow as part of an MCP audit. Correcting its branch assumptions without first redesigning the promotion authority boundary could activate automated merging. Keep this workflow isolated for a separate explicit governance decision.

## 5. CI evidence observed

- VAIXLNS-unified current-main push evidence included successful runs for the unified verification, full activation matrix, and system readiness workflows. This does not establish a live MCP host connection.
- VAIXLNS current-head push evidence included successful conformance and external-integration-policy runs, alongside a failed VX Runtime Verification Gate run. This does not establish ARC-X MCP live execution.
- The latest observed continuous-promotion scheduled run failed before its promotion logic, as described above.

No tests were executed locally during this audit. Workflow definitions and historical run outcomes are not substitutes for a fresh, targeted MCP protocol/host integration test.

## 6. Required next gates

1. Run the existing VX read-only bridge unit tests and ARC-X MCP contract tests in their intended environments.
2. Add dedicated Model Gateway MCP tests for provider allowlisting, environment-only secret handling, prompt/response bounds, redirect rejection, provider error redaction, and explicit invocation behavior.
3. Define one versioned server manifest that records server identity, protocol version, transport, command/entrypoint, tool schemas, capability class, host allowlist, authentication, timeout/size limits, audit fields, and revocation steps. Keep separate server implementations; do not turn the connector runtime into a generic proxy.
4. Register only read-only servers in a local host configuration after the target machine's absolute paths and Python environments are verified. Keep Model Gateway opt-in and separately budgeted.
5. If ChatGPT remote access is required, design a separately hosted remote MCP endpoint with authenticated transport and least-privilege scopes. Do not expose a local development port or treat GitHub connectivity as an MCP bridge.
6. Repair the ARC-X workflow push-branch filter on an isolated branch and verify it with a PR check. Treat the continuous-promotion workflow as a separate high-risk governance change.

## 7. Final audit disposition

| Surface | Source evidence | Live / end-to-end evidence | Disposition |
|---|---|---|---|
| VX read-only MCP | Present, bounded, tests present | Not observed | IMPLEMENTED / UNVERIFIED |
| ARC-X MCP | Present, bounded, tests present | Not observed | CANDIDATE / UNVERIFIED |
| Model Gateway MCP | Present, explicit outbound API calls | Not observed | IMPLEMENTED / UNTESTED |
| Unified connector runtime | Present, fail-closed, disabled by default | No remote probe performed | IMPLEMENTED / UNVERIFIED |
| ChatGPT remote MCP | Design discussion only in inspected docs | Not observed | NOT CONNECTED |
| ARC-X MCP CI push trigger | Branch filter mismatch | Not triggered on Vmain by push filter | DEFECT OBSERVED |
| Continuous promotion | Workflow and write permissions present | Latest run failed before promotion | HIGH-RISK / DO NOT REACTIVATE |

**Conclusion:** MCP source implementations and read-only boundaries exist, but a unified, live, end-to-end MCP federation has not been demonstrated. The next safe milestone is targeted tests and a reviewed server manifest—not enabling broad tool access or automated promotion.
