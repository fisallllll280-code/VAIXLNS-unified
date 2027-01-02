# VAIXLNS Global Repository Auto-Development Federation v1

**State:** experimental integration contract; non-canonical.  
**Authority:** VAIXLNS / VX policy and execution boundaries.  
**Working branch:** `audit/free-stack-integration-2027-01-02`.

## Objective

Connect proven global repository-development tools to the existing VAIXLNS developer studio without replacing its research fabric, tool library, connector runtime, execution fabric, or promotion controls.

## Existing VAIXLNS capabilities reused

- `tools/global_research_runtime.py` and `tools/research_adapters.py`: bounded, commit-pinned, read-only GitHub research against an explicit repository allowlist.
- `tools/tool_library.py`: unified discovery catalog; discovered repositories and provider capabilities are not runnable by default.
- `tools/execution_fabric.py`: fail-closed local execution gateway.
- `integrations/connector_runtime`: connector registry and contract validation.
- `intelligence/openhands_agent_server_adapter.py`: read-only OpenHands health probe for `GET /health` and `GET /server_info`.
- Existing GitHub Actions contracts and the weekly Dependabot configuration.

No parallel agent orchestrator or second tool catalog is introduced.

## Global tool mapping

| Upstream | VAIXLNS role | Evidence / current state |
|---|---|---|
| [GitHub Spec Kit](https://github.com/github/spec-kit) | Specification, planning, task decomposition, reusable workflows and agent integration | MIT LICENSE inspected; assessed, not installed. Outputs must map to VAIXLNS contracts and proof obligations. |
| [OpenHands Agent Canvas](https://github.com/OpenHands/OpenHands) | Self-hosted coding-agent workspace and ACP-compatible agent control | MIT LICENSE inspected; existing VAIXLNS read-only Agent Server adapter and fake-opener tests exist. No live server is configured or connected. |
| [mini-SWE-agent](https://github.com/SWE-agent/mini-swe-agent) | Candidate disposable coding worker | Upstream README recommends it over the older SWE-agent for many use cases. License file was not verified in this review; not admitted, installed, or copied. |
| [GitHub Dependabot](https://github.com/dependabot/dependabot-core) | Dependency and GitHub Actions update PRs | Existing `.github/dependabot.yml` configures weekly pip and GitHub Actions update checks. Service activation was not independently verified. |

The older SWE-agent README points users to mini-SWE-agent as the current development focus. This is why the older agent is not selected as a new runtime.

## Governed development lifecycle

1. **DISCOVER** — use the VAIXLNS global research runtime and explicit repository allowlists.
2. **ASSESS** — inspect repository identity, maintenance signals, license, dependencies, security posture and overlap with existing VAIXLNS capabilities.
3. **SPECIFY** — use Spec Kit processes as an optional specification source; translate outputs into VAIXLNS contracts, acceptance criteria and proof obligations.
4. **AUTHORIZE** — VX policy checks repository scope, task scope, allowed capabilities, data classification and approval receipt.
5. **SANDBOX** — dispatch only to a user-controlled isolated Agent Server and disposable branch/worktree. No host filesystem or production secrets by default.
6. **EXECUTE** — an admitted coding worker proposes changes only inside the task workspace.
7. **VERIFY** — compile, unit/contract tests, security checks, deterministic replay where applicable, and diff review.
8. **PRESERVE** — record source commit, task/spec hash, agent identity, changed paths, test results and evidence references.
9. **PROPOSE** — create a draft PR only after all gates pass.
10. **HUMAN AUTHORITY** — merge, release, production deployment and canonical promotion remain separate explicit decisions.

## Capability boundaries

- Discovery and research: read-only.
- Agent health: read-only.
- Agent session creation, ACP dispatch, workspace mutation and terminal execution: disabled until separate contracts and explicit authorization exist.
- Dependency updates: Dependabot may propose PRs; no automatic merge.
- Repository changes: isolated branch only.
- Production deploy, release, permission changes, external publication and canonical promotion: never automatic.

## Activation requirements

Before coding-agent execution can be called operational:

1. Provision an isolated OpenHands Agent Server under the user's control.
2. Store its URL and session key in a runtime secret manager; never commit credentials or paste them into chat.
3. Verify TLS, identity, network isolation, workspace disposal and egress policy.
4. Extend the current health-only adapter with separately reviewed session/workspace contracts.
5. Add per-task capability grants and explicit approval receipts.
6. Run synthetic tasks and verify complete evidence capture and rollback.
7. Keep PR creation and merge as separate permissions.

## Verification commands

```bash
python -m unittest tests.test_openhands_agent_server_adapter -v
python -m unittest tests.test_dev_toolchain_registry -v
python -m integrations.connector_runtime.cli validate
```

Passing these tests proves the local contracts only. It does not prove that an external Agent Server is live, that Dependabot is active, or that an agent has executed a task.

## Non-goals

- No replacement of VX orchestration or authority.
- No automatic execution of arbitrary upstream repository code.
- No automatic merge, release, deploy, external publication or canonical promotion.
- No copying of upstream source before license and dependency review.
