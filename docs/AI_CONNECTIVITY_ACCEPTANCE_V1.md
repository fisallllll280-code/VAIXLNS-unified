# VAIXLNS AI Connectivity — Acceptance V1

**Status:** Proposed acceptance contract; no provider is enabled by this document.

A provider may move from `SANDBOXED` to `ENABLED` only when every applicable check passes.

| ID | Requirement | Required evidence |
|---|---|---|
| AIC-001 | Provider is explicitly registered | Validated manifest entry |
| AIC-002 | Auth mode is officially supported | Official provider documentation and dated review |
| AIC-003 | Workload identity is least privilege | Issuer, audience, subject and scope mapping |
| AIC-004 | No long-lived key is needed in credentialless mode | Runtime inspection and secret scan |
| AIC-005 | Token expiry is handled | Expiry/renewal tests |
| AIC-006 | Revocation and denial fail closed | Negative integration tests |
| AIC-007 | Provider response conforms to adapter contract | Schema and fixture tests |
| AIC-008 | Model capability claims are verified | Capability evidence per model |
| AIC-009 | Secrets do not enter logs or ledger | Redaction tests and synthetic secret scan |
| AIC-010 | Routing does not cross policy boundaries | Policy and fallback tests |
| AIC-011 | Provider can be disabled immediately | Disable/revoke test |
| AIC-012 | Audit trail is replayable | Event and verification references |

## Release gates

- **G0 — Inventory:** providers and official auth profiles catalogued.
- **G1 — Contract:** manifest and adapter interfaces validated.
- **G2 — Sandbox:** mocked identity and provider tests pass.
- **G3 — Tenant integration:** administrator-configured federation passes end to end.
- **G4 — Security review:** least privilege, revocation, redaction and audit checks pass.
- **G5 — Controlled enablement:** explicit authority decision with evidence references.

Passing unit tests alone does not establish a live provider connection. A provider remains `NOT_CONNECTED` until G3 is evidenced.
