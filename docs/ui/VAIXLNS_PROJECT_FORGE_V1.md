# VAIXLNS Project Forge v1

**Lifecycle:** implemented as an approval-gated integration; not live-connected and not canonical.  
**Execution engine:** OpenHands Software Agent SDK + a separately operated OpenHands Agent Server.  
**Control plane:** VAIXLNS API, durable agent queue, workspace sessions, and VX policy boundary.

## What it does

Project Forge turns a project brief into an implementation task. It submits the task to an isolated Agent Server workspace, where the coding agent is instructed to:

1. inspect the brief and write an implementation plan;
2. build a complete project structure and implement requested features;
3. add setup documentation, dependency manifests and tests;
4. run available formatting, static checks, builds and tests;
5. repair failures and rerun checks;
6. create `DELIVERY_REPORT.md` with exact evidence and known gaps;
7. create `delivery/project-source.zip` without secrets, environment files, VCS data, caches or virtual environments.

The queue result includes the OpenHands conversation ID and workspace path. Review the conversation and generated delivery report in Agent Canvas before accepting the project.

## Existing VAIXLNS components reused

- `workspace/agent_runtime.py`: durable queue, retries and background supervisor.
- `workspace/fabric.py`: workspace sessions, source lineage and agent catalog.
- `api/server.py`: authenticated queue and task-status routes.
- `workspace/ide.html`: Project Forge form, explicit approval and task polling.
- `intelligence/openhands_agent_server_adapter.py`: bounded read-only health probe.
- `workspace/project_forge.py`: project brief validation, sandbox check, SDK adapter and task prompt.

No second agent orchestrator or replacement tool registry is introduced.

## Setup prerequisites

- Python 3.12 or later for the current OpenHands Agent Server package.
- A dedicated Agent Server with an isolated, disposable workspace. Do not point this integration at a host workspace containing personal or production files.
- A model provider or local model endpoint compatible with the OpenHands SDK. Model inference may have usage costs even though the OpenHands components are open source.
- VAIXLNS API authentication configured with `VAIXLNS_API_TOKEN`.

Install the matching OpenHands packages together:

```bash
python -m pip install -r requirements-project-forge.txt
```

The SDK and tools packages are a matched set. Install and upgrade the four packages in one command so the dependency resolver selects compatible versions.

## Secret configuration

Copy `config/project-forge.env.example` into the runtime's secret-management process. Do not commit populated values.

Required server-side settings:

- `VAIXLNS_PROJECT_FORGE_ENABLED=true`
- `VX_OPENHANDS_SANDBOX_ATTESTED=true` only after an operator has verified that the Agent Server is isolated from host and production data.
- `VX_OPENHANDS_AGENT_SERVER_URL`
- `VX_OPENHANDS_SESSION_API_KEY`
- `VX_OPENHANDS_LLM_API_KEY`
- `VX_OPENHANDS_LLM_MODEL`
- Optional `VX_OPENHANDS_LLM_BASE_URL`

Use HTTPS for remote Agent Servers. HTTP is accepted only for loopback addresses. The Agent Server must require authentication and must have a stable `OH_SECRET_KEY` to encrypt sensitive conversation settings. Never expose an unauthenticated Agent Server to a network. Keep it behind a private network or trusted TLS reverse proxy and restrict ingress.

The sandbox attestation is an operator assertion, not an automated proof of isolation. Do not enable Project Forge until the deployment boundary has been independently checked.

## Agent Server deployment

The Agent Server is a separate service and must be provisioned before Project Forge can execute a real build. Follow the security and operations runbook:

- [OpenHands Agent Server Operations v1](../integrations/OPENHANDS_AGENT_SERVER_OPERATIONS_V1.md)

Install `requirements-project-forge.txt` in the VAIXLNS worker environment. Separately install the OpenHands Agent Server package set on the dedicated Agent Server host, configure its session API key and stable encryption key, and start the service under a restricted OS account. Do not assume that installing the VAIXLNS worker dependencies starts or provisions the remote Agent Server.

## Run from the VAIXLNS IDE

1. Start the VAIXLNS API and open `/ide`.
2. Enter the VAIXLNS API token in the IDE's API-token field.
3. Open the **مصنع المشاريع AI** tab.
4. Confirm that the engine configuration is ready.
5. Enter the project name, objective, features and acceptance criteria.
6. Tick the explicit execution approval and start the task.
7. Track it through the durable task queue. A task is not complete until its state is `succeeded`.
8. Open the returned conversation in Agent Canvas and inspect the files, test evidence, `DELIVERY_REPORT.md` and `delivery/project-source.zip`.

API:

- `GET /workspace/project-forge/status` — configuration status only; does not expose secrets or probe the server.
- `POST /workspace/project-forge/probe` — authenticated, read-only live check of Agent Server `/health` and `/server_info`; returns no credentials and grants no execution authority.
- `POST /workspace/project-forge` — requires API authentication and `confirm_execution=true`.

Run the live probe before the first build:

```bash
curl --fail-with-body -X POST http://127.0.0.1:8000/workspace/project-forge/probe \
  -H "Authorization: Bearer $VAIXLNS_API_TOKEN"
```

A `health_check_passed` result confirms only that the Agent Server health endpoints responded. It does not prove workspace isolation, model inference, SDK compatibility, or successful project generation.
- `GET /workspace/tasks/{task_id}` — retrieve the durable task result.

Project Forge jobs use one attempt because a failed agent run may have partially changed its isolated workspace. Retrying automatically could create duplicate projects.

## Authority and safety boundaries

- The API process does not run generated shell commands. It submits work to the separate Agent Server.
- Only the dedicated Project Forge route can enqueue this agent. Generic queue and direct-run routes reject it.
- The project brief is bounded before it enters the durable queue.
- Remote Agent Server URLs require HTTPS; credentials are never returned by the status API.
- The task prompt forbids reading host secrets, accessing files outside the assigned workspace, weakening security controls, publishing, pushing, merging, deploying, purchasing or changing permissions.
- Generated project output remains in the isolated workspace. The result is not a GitHub commit or a production deployment.
- A successful SDK return is not an independent verification of the generated software. Inspect and rerun the project tests before use.

## Verification

```bash
python -m unittest tests.test_project_forge -v
python -m unittest tests.test_dev_toolchain_registry -v
python -m unittest tests.test_openhands_agent_server_adapter -v
```

These tests validate configuration gates, brief bounds, URL validation, safe task construction and mocked SDK interaction. They do not claim a live Agent Server connection or a completed external project build.
