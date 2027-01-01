# VAIXLNS Eternal Memory + Obsidian + Agent Skills V1

**Status:** IMPLEMENTED CANDIDATE — isolated module and mock tests added; no live agent integration.
**Default mode:** local-first, sandbox-only, no external sync, no automatic skill execution.

## 1. Purpose

Provide a durable Markdown knowledge vault that an agent can use through explicit capabilities. Obsidian remains an optional user interface; the vault format is ordinary Markdown and does not require Obsidian to run.

## 2. Components

| Component | Implementation | Boundary |
|---|---|---|
| Knowledge Vault | `integrations/knowledge_vault/engine.py` | Markdown files under configured root |
| Note Graph | `build_index()` | Wikilinks, Markdown links, backlinks, unresolved links |
| Event Memory | `.vaixlns/events.jsonl` | Append-only hash-linked audit records |
| Skill Draft Compiler | `compile_skill_draft()` | Produces reviewable Markdown; never executes |
| Permission Boundary | `VaultConfig.read_paths/write_paths` | Explicit path-prefix allowlists |
| Agent Adapter | Not yet connected | Future Hermes/MCP adapter must call this API only |

## 3. Data layout

```text
vault/
  notes/                 # durable knowledge notes
  sources/               # source records and extracted references
  skills/
    drafts/              # generated, unapproved skill drafts
  .vaixlns/
    events.jsonl         # append-only hash chain
```

Suggested note frontmatter:

```yaml
---
id: unique-stable-id
kind: note
status: candidate
created_at: ISO-8601
source_refs: []
tags: []
---
```

The engine currently stores Markdown as supplied. It does not silently rewrite user notes or invent provenance metadata.

## 4. Security model

- Read and write grants are separate and default to narrow folders.
- Absolute paths, traversal, reserved audit paths, non-Markdown files, and symlink traversal are rejected.
- Per-file size is bounded.
- Writes use a temporary file and atomic replacement.
- Skill output is marked `draft`, `execution: disabled`, and `approval_required: true`.
- `KnowledgeVaultAgentGateway` exposes only `read_note`, `write_note`, and `create_skill_draft`; unknown operations (including execution) fail closed.
- `verify_current_notes()` checks current note bytes against each note's latest recorded write hash; this complements, but does not replace, hash-chain verification.
- No shell, browser, plugin, network, or model call is made by this module.
- Audit hashes provide tamper evidence, not a digital signature or protection against an attacker who can rewrite the entire vault and ledger.
- The current implementation is a single-process local component; production multi-process locking, filesystem-specific race hardening, encryption-at-rest, backups, and external identity are not claimed.

## 5. Agent gateway and Hermes integration contract

`KnowledgeVaultAgentGateway` is a local adapter boundary that a future Hermes/MCP transport may call. It is not a live Hermes connector, MCP server, or account integration. It accepts only strict request objects and applies a second set of read/write path grants in addition to the vault's own grants.

Available operations: `read_note`, `write_note`, `create_skill_draft`. There is deliberately no `execute_skill`, shell, arbitrary file, or network operation. The gateway does not trust agent-provided tool names or permissions.

Hermes must be treated as an external agent, not trusted as the permission authority. Integration must:

Hermes must be treated as an external agent, not trusted as the permission authority. Integration must:
1. Receive a scoped vault capability from VAIXLNS.
2. Expose only the configured note read/write operations.
3. Never mount the whole home directory by default.
4. Keep skill creation separate from skill approval and execution.
5. Record every accepted mutation and its source/task reference.
6. Deny unknown tools and paths by default.
7. Require a human approval gate for writes outside a disposable sandbox.

No Hermes portal login, account linking, API key, or external agent connection is performed by this repository change.

## 6. Tests

Run:

```bash
python -m pytest -q tests/test_knowledge_vault.py
```

Tests are mock/local filesystem tests only. They do not establish security against privileged local attackers, multi-process races, Hermes compatibility, or production suitability.

## 7. Promotion gates

- [x] Add local capability gateway with fail-closed operation allowlist.
- [x] Add current-note hash verification against latest write events.
- [ ] Execute unit tests in repository CI.
- [ ] Add property-based path traversal and symlink tests.
- [ ] Add cross-process ledger locking and crash-recovery tests.
- [ ] Add backup/restore and ledger replay tests.
- [ ] Review threat model and filesystem platform behavior.
- [ ] Build Hermes adapter behind explicit capability grants.
- [ ] Validate Obsidian interoperability on real vault fixtures.
- [ ] Human review before any external sync or production enablement.

## 8. Source inspiration

This design follows the concepts in the supplied five-video sequence: Obsidian's Markdown vault and durable links; LLM wiki-style source-to-note transformation; layered second-brain retrieval; reusable agent skills; and folder-level agent permissions. The video links supplied were truncated, so the implementation does not claim to have independently verified their full content.


## Hermes MCP connection (local stdio)

The repository includes `integrations.knowledge_vault.mcp_server`, an MCP stdio server. It exposes only note listing/search/read, bounded note writing, inert skill-draft creation, and integrity verification. The vault root is fixed by the host process environment (`VAIXLNS_VAULT_ROOT`); the agent cannot choose a new root or expand its folder grants.

Install the repository dependencies, initialize a vault with `initialize_vault("./VAIXLNS-Vault")`, then add a local stdio server to Hermes `config.yaml`:

```yaml
mcp_servers:
  vaixlns_knowledge_vault:
    command: "python"
    args: ["-m", "integrations.knowledge_vault.mcp_server"]
    cwd: "/absolute/path/to/VAIXLNS-unified"
    env:
      VAIXLNS_VAULT_ROOT: "/absolute/path/to/VAIXLNS-Vault"
    tools:
      include:
        - list_notes
        - search_notes
        - read_note
        - verify_integrity
        - create_skill_draft
        # Enable write_note only if this agent should edit notes.
```

Use Hermes' MCP configuration/connection review to install and test the server, and keep `write_note` excluded until the selected folder scope is reviewed. Hermes' `mcp_servers` supports local stdio commands and per-server tool filtering. This example is a template; it does not edit the user's Hermes configuration or start the server. The MCP SDK uses stdio for local subprocess servers and requires Python 3.11+.

No Hermes account sign-in is needed for this local MCP bridge. Any hosted Hermes connector/account authorization is a separate user-controlled step.
