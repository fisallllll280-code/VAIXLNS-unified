# VAIXLNS Deep Chat Platform v1

**State:** UI shell and local-provider conversation path implemented on the feature branch. This is not a claim of parity with ChatGPT or that all listed suites are live.

## Product definition

VAIXLNS Deep Chat is the primary interaction surface for the VAIXLNS engineering workspace. It resembles a familiar conversational assistant while exposing project context, tools, agents, workflows, artifacts, evidence, and governed execution as first-class workspace objects.

The chat is a control surface, not the authority layer. It may propose work and invoke registered capabilities; policy and approval gates decide whether actions may execute.

## Interaction layout

- **Conversation rail:** durable sessions and project conversations.
- **Central thread:** messages, execution summaries, artifacts and action results.
- **Composer:** natural-language intent plus explicit mode (chat, build, authorized website capture, research, agent).
- **Context inspector:** active project, connected model/provider state, tools, evidence, policy and execution status.
- **Workspace links:** Unified Control Plane and Repository IDE.

## Capability map

1. **Chat and context:** session history, source-linked context, project continuity.
2. **Model fabric:** provider discovery, local inference first, explicit provider selection, no silent paid fallback.
3. **Build Studio:** project brief → spec → files → tests → preview → approval.
4. **Clone Studio:** authorized website capture and separately governed source-repository import.
5. **Repository IDE:** inspect/edit workspace files through drafts and explicit apply.
6. **Agent Studio:** role-specialized agents, durable queues, handoffs and status.
7. **Research Studio:** connected search and source/evidence records.
8. **Integration Fabric:** connectors, capability resolution, identity and least privilege.
9. **Knowledge and memory:** durable session/project artifacts with provenance, versioning and retrieval.
10. **Verification and release:** test evidence, policy decisions, approval center, preview and controlled deployment.
11. **Operations:** event ledger, runtime health, observability and cross-platform clients.

## Current live UI behavior in this slice

- Session list, session creation, loading and durable message storage.
- Local provider inference through the existing `/ai/infer` endpoint.
- Website capture through `/workspace/clone/from-chat` when the user explicitly confirms authorization.
- Links to the existing control plane and Repository IDE.
- API token is held in page memory only; it is not written to localStorage.

## Not yet live

- Cloud model providers and account-wide model federation.
- Tool calling / dynamic capability planning from chat.
- Git repository import, package/build sandboxes, full application reconstruction.
- Build Studio file generation and test execution initiated directly from the chat.
- Agent orchestration as a native chat tool.
- Live research connectors, knowledge sync, deployment and cross-device real-time sync.

These must be delivered as separately testable adapters and workflows. A UI label is not evidence of connectivity.

## Governance

All mutations are scoped to a workspace and produce provenance. Secrets remain server-side. External writes, commits, pushes, deployments and canonical promotions require explicit approval. Imported source is untrusted input and must not execute during intake. Website capture remains bounded and respects authorization and robots policy.

## Implementation sequence

A. Conversation shell and session persistence (this slice).
B. Unified capability/tool registry exposed to chat with policy preflight.
C. Repository import adapter and isolated build/test runner.
D. Build Studio with multi-file drafts and preview.
E. Agent orchestration and evidence-linked handoffs.
F. Model/provider federation and research connectors.
G. Cross-platform client shell, synchronization and release governance.


## Integration Auditor and Safe Completion v1

The Deep Chat workspace now exposes an evidence-aware integration auditor:
- `GET /workspace/integrator/audit` inventories declared platform capabilities, configured connector states, provider states, agent supervisor health, workspace indexing, and registry integrity.
- `POST /workspace/integrator/complete` performs only bounded local maintenance: rebuilds the local knowledge index and invokes the deterministic, read-only `architecture_analyst` workspace agent when registered.
- The chat UI provides **جرد النواقص** and **فحص وتكملة المنظومة تلقائياً** actions and displays the resulting findings in the conversation.

The auditor deliberately does not convert `specified`, `discovered`, or `configured_not_probed` into `connected` or `verified`. External account linking, provider credentials, production deployments, publishing, domain/secret changes, source execution, Git writes, and canonical promotion remain blocked pending the relevant authorization and independent evidence.

**Completion boundary:** this is automatic detection plus safe local completion, not a claim that every external integration is connected. A missing provider adapter still requires its scoped implementation, account authorization, health probe, contract tests, and evidence.
