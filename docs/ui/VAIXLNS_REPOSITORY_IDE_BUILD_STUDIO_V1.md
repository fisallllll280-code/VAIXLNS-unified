# VAIXLNS Repository IDE & Build Studio v1

## Purpose

Add a repository-native code workbench to the existing VAIXLNS workspace rather than creating a second project. The IDE is served at \`/ide\` and linked from the existing \`/dashboard\`.

## Implemented

- Allowlisted text-file tree and content reads rooted at \`VAIXLNS_REPO_ROOT\`.
- Monaco Editor browser surface with a plain-text fallback if its pinned CDN loader is unavailable.
- Durable SQLite edit drafts with base SHA-256, optimistic concurrency checks, preserved prior content, and explicit authenticated apply.
- New nested text-file creation through a draft; no delete, shell, arbitrary command execution, commit, push, or deployment action.
- App starter template that creates an editable single-file HTML/CSS/JavaScript project as a draft.
- Evaluated tool catalog for Monaco, OpenHands Agent Canvas/SDK, GitHub MCP Server, Appsmith, Supabase, Firecrawl and Vercel, with upstream license/service status and VAIXLNS integration state.

## API

- \`GET /ide\`
- \`GET /workspace/editor/tree?q=&limit=\`
- \`GET /workspace/editor/file?path=\`
- \`GET /workspace/editor/drafts?limit=\`
- \`POST /workspace/editor/drafts\`
- \`POST /workspace/editor/drafts/{draft_id}/apply\`

All reads require a Bearer token when \`VAIXLNS_API_TOKEN\` is configured. Draft creation and apply always require it. The browser holds the token only in page memory; it is not written to local storage.

## File safety

- Root-confined relative paths only; traversal and symlink paths are rejected.
- Text suffix allowlist, 500 KiB per-file limit, blocked secret/key paths, private-key content rejection.
- No shell execution or automatic package installation.
- Draft creation captures the file's current SHA-256. Apply fails closed if the file changed after it was opened or drafted.
- Existing content is preserved in the durable draft record before an apply; this editor has no delete operation.

## Tool integration policy

The catalog records upstream projects and their licensing, but listing is not installation or live connectivity. MIT/Apache source reuse requires retaining notices and respecting each project's complete license and dependency obligations. Hosted services such as Firecrawl and Vercel are integrated through APIs, not copied as source code. OpenHands runtime execution remains unavailable until a scoped, isolated Agent Server connection passes health and safety checks.

## Known limitations

- Monaco is loaded from a pinned CDN distribution; a plain-text editor remains available if the CDN is unavailable. A bundled ESM build is a future packaging improvement.
- This editor writes to the configured local repository workspace. It does not create Git commits, push branches, or open pull requests.
- The app starter is a deterministic static template, not an AI code-generation claim.
- OpenHands, Appsmith, and additional providers are cataloged as candidates; they are not silently installed or started.
- Cross-platform execution, isolated build/test runners, preview hosting, multi-file project scaffolding, and a full visual drag-and-drop app builder remain future acceptance gates.

## Verification

Run \`python -m pytest tests/test_workspace_ide.py tests/test_workspace_fabric.py -q\`.
A passing test suite proves local editor behavior only; it does not prove a deployed UI, live OpenHands runtime, remote GitHub write access, or production app publishing.
