# OpenHands Agent Server Operations v1

**Status:** deployment runbook; no server has been provisioned or started by this change.
**Purpose:** provide the isolated execution endpoint consumed by VAIXLNS Project Forge.
**Official references:** OpenHands SDK Agent Server architecture and security guidance:
- https://docs.openhands.dev/sdk/arch/agent-server
- https://docs.openhands.dev/sdk/guides/agent-server/docker-sandbox

## 1. Choose the trust boundary

Use a dedicated VM or host for the Agent Server. Do not point it at a personal workstation, a production host, or a directory containing unrelated files.

- If VAIXLNS and Agent Server run on the same host, bind the Agent Server to `127.0.0.1` and use a loopback URL.
- If VAIXLNS connects from another host, use a private network and TLS termination at a trusted reverse proxy. Restrict ingress to the VAIXLNS service only.
- Never expose an unauthenticated Agent Server to the public internet.
- Run the service as a dedicated unprivileged OS account. Give it access only to its own state and disposable project workspace.
- Do not mount the Docker socket or use privileged containers as a shortcut. If Docker-based execution is selected, use the documented isolated Docker workspace/runtime design and assess its host boundary separately.

The Agent Server can execute shell commands and read/write its configured workspace. Treat project briefs and repository contents as untrusted input.

## 2. Install a matched OpenHands package set

Use a dedicated Python 3.12+ virtual environment on the Agent Server host. Install the four related packages together so dependency resolution can select compatible versions:

```bash
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install openhands-sdk openhands-tools openhands-workspace openhands-agent-server
```

For repeatable operations, capture and review the resolved package versions after a successful installation, then pin those versions in the deployment's own lock/constraints file. Do not assume an unbounded latest-version install is reproducible.

## 3. Configure server-side secrets

Provide these variables through the host's secret manager or service manager, never through Git:

- `OH_SESSION_API_KEYS_0`: long random session API key.
- `OH_SECRET_KEY`: separate long random encryption key; preserve it across restarts and backups.
- `OH_ALLOW_CORS_ORIGINS_0`: only when a browser client needs direct cross-origin access; omit for server-to-server VAIXLNS use.

Generate two independent random values using the organization's approved secret manager. Do not reuse the VAIXLNS API token, the LLM provider key, or each other.

The VAIXLNS worker separately needs:
- `VX_OPENHANDS_AGENT_SERVER_URL`
- `VX_OPENHANDS_SESSION_API_KEY` (same value as the Agent Server session key)
- `VX_OPENHANDS_LLM_API_KEY`
- `VX_OPENHANDS_LLM_MODEL`
- optional `VX_OPENHANDS_LLM_BASE_URL`

Keep the model credential in the VAIXLNS worker's secret store. Do not place it on the Agent Server host unless the chosen deployment architecture explicitly requires it.

## 4. Start the Agent Server

For a same-host development or controlled single-host deployment:

```bash
python -m openhands.agent_server --host 127.0.0.1 --port 8000
```

For a remote deployment, bind only on the private interface needed by the reverse proxy, require the session key, terminate TLS at the trusted proxy, and firewall the backend port so only the proxy can reach it. Do not copy a public-facing bind command without first configuring those controls.

Persist the Agent Server state/workspace directory on an appropriately permissioned volume. Back up the encryption key and state together. Losing or changing `OH_SECRET_KEY` can make previously encrypted settings unrecoverable.

## 5. Verify readiness without running an agent

From the VAIXLNS runtime environment, configure the URL and session key, then run:

```bash
python - <<'PY'
from intelligence.openhands_agent_server_adapter import OpenHandsAgentServerAdapter
result = OpenHandsAgentServerAdapter(timeout_seconds=10).probe()
print(result)
raise SystemExit(0 if result.get("status") == "health_check_passed" else 1)
PY
```

The adapter checks `/health` and `/server_info` only. It does not create a conversation or execute code. A passing health check is necessary but does not prove sandbox isolation or a successful project build.

Expected VAIXLNS configuration:
- `VAIXLNS_PROJECT_FORGE_ENABLED=true`
- `VX_OPENHANDS_SANDBOX_ATTESTED=true` only after an operator has verified the actual isolation boundary.
- The Agent Server URL and credentials listed above.

Do not set the attestation flag merely to make the status page green. It is an operator assertion, not an automated security test.

## 6. First controlled project build

1. Keep the first run to a disposable, non-sensitive sample project.
2. Open VAIXLNS `/ide` → **مصنع المشاريع AI**.
3. Confirm the engine status, provide a small brief and explicitly approve the run.
4. Track the task until it reaches a terminal state.
5. Inspect the Agent Canvas conversation, generated files, `DELIVERY_REPORT.md`, and `delivery/project-source.zip`.
6. Independently extract the ZIP into a clean temporary directory and rerun its documented tests/build.
7. Record the run ID, conversation ID, commit/version of the worker, package versions, test commands and results in the VAIXLNS evidence ledger.

A task result of `agent_run_returned` alone is not acceptance evidence. Verify the final artifact and test output. No push, merge, publish, deployment or canonical promotion is part of this first-run procedure.

## 7. Operational failure handling

- A health failure: keep Project Forge disabled; check DNS, TLS, firewall, service logs and API-key configuration without printing secrets.
- SDK import failure: install the four packages together in the VAIXLNS worker environment and record their resolved versions.
- Interrupted Project Forge job: inspect the isolated workspace before manually starting a new task. Project Forge uses one attempt to avoid accidental duplicate builds.
- Incomplete delivery: preserve the workspace and logs for review; do not report success or promote the artifact.
- Credential rotation: update both sides through secret management and restart/reload in a controlled window. Never paste credentials into chat or commit them.

## 8. Completion gates

| Gate | Evidence required |
|---|---|
| Server provisioned | Host/service identity and restricted workspace path |
| Authentication | Session API key required; no anonymous access |
| Transport | Loopback or private network + TLS |
| Secret persistence | Stable `OH_SECRET_KEY` stored securely |
| Health | VAIXLNS read-only probe passes |
| Isolation | Operator-reviewed boundary; attestation justified |
| Live build | Real sample conversation and workspace output |
| Artifact QA | ZIP inspected; tests rerun independently |
| Governance | Evidence recorded; no external release without separate approval |

Until these gates are evidenced, lifecycle remains `CONTRACTS_AND_CI_PASSED_NOT_LIVE_CONNECTED`.
