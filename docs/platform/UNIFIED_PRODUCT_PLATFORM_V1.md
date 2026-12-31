# VAIXLNS Unified Product Platform v1

**State:** PROPOSED architecture and capability inventory.  
**Scope:** Build native VAIXLNS capabilities corresponding to the useful product workflows of Vercel, Floot, Notion and Product Hunt, joined by one governed platform. This is not a claim of feature parity or live provider connectivity.

## 1. Product outcome

One VAIXLNS workspace provides:
- **Build Studio (Floot-like):** project briefs, visual/code app construction, component library, backend/data/auth setup, test runs, previews and gated publishing.
- **Deploy Studio (Vercel-like):** project/repository linking, build/deployment history, preview environments, domains, runtime logs, environment configuration and rollback proposals.
- **Knowledge Studio (Notion-like):** pages, nested knowledge spaces, structured databases, templates, search, relations, version history and controlled synchronization.
- **Discovery Studio (Product Hunt-like):** product catalog, category exploration, launch monitoring, feature comparisons, market signals, evaluation and launch preparation.
- **Website Intelligence:** authorized URL capture, resource inventory, offline snapshots, structure analysis and reconstruction of original interfaces from permitted source material.

## 2. Shared VAIXLNS control plane

All suites use the same:
1. Identity and workspace boundary.
2. Capability resolver and deny-by-default policy engine.
3. Project graph linking repositories, deployments, knowledge pages, products and evidence.
4. Workflow orchestrator with resumable jobs and bounded retries.
5. Append-only evidence ledger with source, actor, timestamps, hashes and result.
6. Unified search across authorized connected sources and local artifacts.
7. Audit/observability and health probes.
8. Secret-manager boundary; secret values never appear in UI, logs or Git.
9. Approval center for external writes and irreversible operations.
10. Cross-platform adapters for web, desktop and mobile clients.

**Authority boundary:** providers execute bounded operations. VAIXLNS owns identity, authorization, workflow policy, verification, evidence and promotion. A successful provider API call is not proof of business correctness.

## 3. Capability suites

### 3.1 Deploy Studio — Vercel-equivalent workflows
- Discover projects and linked repositories.
- Read build/deployment state and runtime logs.
- Create preview deployments in isolated environments.
- Compare a proposed release with the current live source.
- Manage domains, production promotion and rollback through explicit approval gates.
- Configure environment variables via a secret reference, never by exposing values in the console.

### 3.2 Build Studio — Floot-equivalent workflows
- Convert a project brief into a traceable specification.
- Generate and edit pages, components, styles, endpoints and data models.
- Provision supported database/auth/storage resources through approved providers.
- Run type checks, unit/contract tests and preview validation.
- Maintain checkpoints and reversible project history.
- Publish only after explicit release approval and evidence review.

### 3.3 Knowledge Studio — Notion-equivalent workflows
- Create spaces, pages, nested documents and reusable templates.
- Define typed databases, properties, relations and views.
- Search, filter, link and cite knowledge objects.
- Synchronize selected Notion content with VAIXLNS using explicit scope and conflict policies.
- Preserve provenance and revision history; imported data is not automatically canonical.

### 3.4 Discovery Studio — Product Hunt-equivalent workflows
- Discover products by category, use case, date and signal.
- Compare product capabilities, pricing claims, integrations and constraints.
- Record evidence and confidence for each finding.
- Convert selected products into experiments, integration candidates or build tasks.
- Prepare launch assets and checklists; submission remains an external approved action.

### 3.5 Website Intelligence
- Capture public or user-authorized pages and assets.
- Produce deterministic offline snapshots with a resource manifest.
- Analyze navigation, layout, design tokens, forms and visible interaction states.
- Rebuild an original VAIXLNS-native interface from lawful inputs.
- Record unavailable resources and capture limitations; do not imply that a static snapshot contains server-side logic.

## 4. Shared object model

`Workspace → Project → Artifact → Capability → Workflow Run → Evidence → Approval → Release`

Every object has a stable ID, owner/workspace, provenance, lifecycle state, content digest where applicable, parent references and audit events. Provider-specific IDs remain external references, not VAIXLNS primary keys.

## 5. End-to-end workflow

`Discover → Evaluate → Approve Scope → Create Project → Build → Test → Preview → Verify → Approve Release → Deploy → Observe → Preserve`

Failures create evidence and resumable work items; they do not silently delete prior state. Deployment, domain changes, Notion writes, Product Hunt submission, and secret changes are gated external effects.

## 6. Implementation phases

| Phase | Deliverable | Exit evidence |
|---|---|---|
| A | Unified shell, workspace/project model, capability registry | schema validation, navigation and access tests |
| B | Knowledge Studio and Notion adapter | scoped read/write sync tests, conflict replay |
| C | Build Studio and Floot adapter | project creation, edit, test and preview evidence |
| D | Deploy Studio and Vercel adapter | preview deploy, logs, approval-gated promotion test |
| E | Discovery Studio and Product Hunt adapter | catalog retrieval, comparison provenance |
| F | Website Intelligence | offline snapshot integrity, resource manifest and rights checks |
| G | Cross-suite workflows | end-to-end replay, policy tests, audit completeness |

## 7. Current implementation boundary

The current repository has an experimental integration registry and an OpenHands read-only health adapter. The four product providers remain DISCOVERED; this capability registry is PROPOSED. The existing Floot account has two relevant projects—VAIXLNS Evidence Fabric and VAIXLNS Ω∞ Integration Console—but this document does not claim either has been modified by this phase.

The Floot account currently reports its daily build-action allowance exhausted until **2026-12-31 11:00 UTC**. Repository-side architecture and UI work can proceed; Floot project edits and runtime tests must wait for the allowance to reset.

## 8. Non-goals and safeguards

- No cloning of private workspaces, credentials, protected APIs or proprietary backend code.
- No bypassing authentication, paywalls, robots restrictions or rate limits.
- No unapproved production deployment, public launch or external write.
- No automatic canonical promotion from imported pages, generated code or product research.
- No assertion of full parity with the source products until each capability has its own tests and evidence.

## 9. Status vocabulary

`PROPOSED → DISCOVERED → CONFIGURED → CONNECTED → OPERATIONAL → VERIFIED → CANONICAL`

A capability may be implemented while its provider remains disconnected. State transitions require evidence and the appropriate authority; UI labels must show that distinction.
