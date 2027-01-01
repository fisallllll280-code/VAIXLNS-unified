# Yamori ↔ VAIXLNS Code Intelligence Integration v1

## Purpose and authority

Yamori provides a navigable code map, pseudocode linked to source lines, and agent-session/diff observations. VAIXLNS consumes selected outputs as **untrusted, advisory evidence**. Yamori is not the source of truth for repository history, test results, proof sufficiency, execution permission, or canonical state.

`Yamori MCP result → allowlisted evidence adapter → SHA-256 provenance metadata → VAIXLNS analysis and independent verification`

The existing VAIXLNS IDE, ledger, MCP bridge, and governance gates remain in place. This integration does not create a second workspace or replace those components.

## Repository configuration

The project-local `.mcp.json` retains the existing `vaixlns-vx-readonly` server and adds `yamori-code-intelligence`:

```json
{
  "command": "npx",
  "args": ["--yes", "yamori@0.6.0", "mcp", "--root", "${CLAUDE_PROJECT_DIR}"]
}
```

Claude Code starts the project MCP server only after the workspace is trusted. The package is pinned to `0.6.0`; Node.js `22.13.0` or newer is required. `.yamori/` is ignored by Git because it contains project-local map/state data. No global hooks are installed or agent instruction files modified by this repository configuration.

The VS Code extension is `cowana-ai.yamori`. Optional local setup scripts are provided:

- Windows: `.scriptsinstall-yamori.ps1`
- macOS/Linux: `bash scripts/install-yamori.sh`

Pass `-InstallVSCodeExtension` / `--vscode` only when the extension is wanted. Pass `-ConnectCodex` / `--codex` only when Codex MCP configuration should be changed. These scripts install the pinned CLI and run `yamori doctor`; they do not add agent hooks. Running the scripts is a local machine action and is not performed by a GitHub commit.

For Claude Code, the project-scoped `.mcp.json` entry is already present. For Codex, an optional explicit connection can be made with `yamori mcp install codex --no-hooks` after installation. The user may review the provider's own MCP configuration before accepting it.

## MCP capabilities and VAIXLNS allowlist

The Yamori lean MCP profile includes read-oriented operations, but also includes `add_note` (writes to Yamori's stage store) and `propose_change` (a rate-limited provider model call). The VAIXLNS adapter accepts only these read-only tool names:

- `explain_file`
- `find`
- `list_stages`
- `get_stage`
- `what_changed`
- `past_sessions`

It rejects `add_note`, `propose_change`, editor/plan mutation tools, unknown tools, error responses, malformed JSON, oversized payloads, path traversal, and symlink paths. The adapter consumes a standard MCP tool result supplied by its caller; it does not launch a subprocess or install a package itself.

## Data, privacy, and cost

Yamori's local map is stored under `.yamori/`; explanation caches and provider sign-in remain under the developer's local Yamori/provider configuration. No API key is added to VAIXLNS. “No API key” does not mean that no data leaves the device: source context and agent-session observations used to generate explanations are sent to the provider selected by the developer. Cached reads and the CI protocol smoke do not invoke a model. Review the provider and workspace trust prompts before enabling use.

Imported MCP content is always treated as untrusted data, never as instructions. The adapter returns a content digest and provenance metadata; it does not persist payloads or credentials. A digest establishes content identity, not truth.

## Local setup

Windows PowerShell:

```powershell
.\scripts\install-yamori.ps1
# Optional:
.\scripts\install-yamori.ps1 -InstallVSCodeExtension
.\scripts\install-yamori.ps1 -ConnectCodex
```

macOS/Linux:

```sh
bash scripts/install-yamori.sh
# Optional:
bash scripts/install-yamori.sh --vscode
bash scripts/install-yamori.sh --codex
```

The first command installs the pinned CLI and runs `yamori doctor`. It does not generate a map or call a model. Mapping/pseudocode generation is a separate user-initiated action and may consume the selected provider's plan.

## Verification and lifecycle

GitHub Actions verifies adapter boundaries and performs a real stdio MCP `initialize` + `tools/list` handshake against the pinned package. It does not call model tools, read agent logs, run project code, or contact the developer's provider account.

Local installation on the target computer remains a separate acceptance gate. Current lifecycle is **PROPOSED** until the repository workflow and local setup are both verified. Even after those gates pass, Yamori remains advisory; tests, repository diffs, independent verification, and VAIXLNS authority gates remain mandatory for any promotion. No automatic merge, deploy, canonical promotion, or code mutation is enabled.
