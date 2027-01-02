"""Small local-first FastAPI surface for VAIXLNS durable execution state."""
from __future__ import annotations

import hmac
import json
import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from infra.durable_store import DurableEventStore
from infra.vlns_server_client import ServerConfig, VLNSServerClient
from infra.server_federation import ServerFederation, FederationRegistryError
from workspace.fabric import WorkspaceFabric
from workspace.editor import EditorError, WorkspaceEditor
from workspace.agent_runtime import AgentSupervisor, DurableAgentQueue
from integrations.connector_runtime.registry import ConnectorRegistry
from integrations.provider_runtime import LocalProvider, ProviderUnavailable
from workspace.chat_intake import ChatIntakeError, capture_from_chat
from workspace.system_integrator import audit_system, complete_safe_gaps
from tools.tool_library import ToolLibrary
from telemetry.langfuse_bridge import configure_langfuse_exporter
from workspace.project_forge import ProjectBrief, ProjectForge, ProjectForgeConfig, ProjectForgeError
from integration_studio.planner import build_plan as build_omega_integration_plan, PlanError as OmegaPlanError


DB_PATH = Path(os.getenv("VAIXLNS_DB_PATH", "var/vaixlns/events.db"))


class EventRequest(BaseModel):
    event_id: str = Field(min_length=1)
    event_type: str = Field(min_length=1)
    aggregate_id: str = Field(min_length=1)
    actor_id: str = Field(min_length=1)
    capability: str = ""
    payload: dict[str, Any] = Field(default_factory=dict)


class SnapshotRequest(BaseModel):
    snapshot_id: str = Field(min_length=1)
    state: dict[str, Any] = Field(default_factory=dict)
    lineage: list[str] = Field(default_factory=list)


class WorkspaceSessionRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)


class WorkspaceMessageRequest(BaseModel):
    role: str = "user"
    content: str = Field(min_length=1, max_length=20000)
    agent_id: str | None = None


class WorkspaceIndexRequest(BaseModel):
    extra_roots: list[str] = Field(default_factory=list, max_length=10)


class LocalInferenceRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=8000)
    model: str | None = Field(default=None, max_length=200)


class WorkspaceAgentRunRequest(BaseModel):
    agent_id: str = Field(min_length=1, max_length=80)
    task: str = Field(min_length=1, max_length=4000)
    session_id: str | None = None


class ProjectForgeRequest(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    objective: str = Field(min_length=10, max_length=4000)
    features: list[str] = Field(default_factory=list, max_length=20)
    acceptance_criteria: list[str] = Field(default_factory=list, max_length=20)
    preferred_stack: list[str] = Field(default_factory=list, max_length=12)
    constraints: list[str] = Field(default_factory=list, max_length=20)
    confirm_execution: bool = False


class ChatCloneRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=20000)
    authorized: bool = False
    respect_robots: bool = True


class EditorDraftRequest(BaseModel):
    path: str = Field(min_length=1, max_length=512)
    content: str = Field(max_length=512_000)
    expected_sha: str = Field(default="", max_length=64)


class ToolLibraryExecuteRequest(BaseModel):
    tool_id: str = Field(min_length=1, max_length=200)
    args: dict[str, Any] = Field(default_factory=dict)
    request_id: str = Field(default="", max_length=200)


def _authorized(authorization: str | None) -> bool:
    token = os.getenv("VAIXLNS_API_TOKEN")
    if not token or not token.strip():
        return False
    if not authorization or not authorization.startswith("Bearer "):
        return False
    provided = authorization.removeprefix("Bearer ").strip()
    return hmac.compare_digest(provided, token)


def create_app(db_path: str | Path = DB_PATH, workspace_root: str | Path | None = None) -> FastAPI:
    app = FastAPI(title="VAIXLNS Runtime API", version="1.2.0")
    store = DurableEventStore(db_path)
    root = Path(workspace_root or os.getenv("VAIXLNS_REPO_ROOT", str(Path(__file__).resolve().parents[1]))).resolve()
    default_workspace_db = Path(db_path).with_name(Path(db_path).stem + ".workspace.db")
    workspace_db = Path(os.getenv("VAIXLNS_WORKSPACE_DB_PATH", str(default_workspace_db)))
    workspace = WorkspaceFabric(workspace_db, root)
    app.state.workspace_fabric = workspace
    editor_db = Path(os.getenv("VAIXLNS_EDITOR_DB_PATH", str(Path(db_path).with_name(Path(db_path).stem + ".editor.db"))))
    editor = WorkspaceEditor(editor_db, root)
    app.state.workspace_editor = editor
    app.state.tool_library = ToolLibrary(Path(__file__).resolve().parents[1])
    queue_path = Path(os.getenv("VAIXLNS_AGENT_QUEUE_DB_PATH", str(Path(db_path).with_name(Path(db_path).stem + ".agent-jobs.db"))))
    agent_queue = DurableAgentQueue(queue_path)

    def _run_agent_job(agent_id: str, task: str, session_id: str | None = None) -> dict[str, Any]:
        if agent_id == "project_forge":
            result = ProjectForge.from_env().run_json(task)
            if session_id:
                workspace.add_message(
                    session_id, "agent", json.dumps(result, ensure_ascii=False, sort_keys=True),
                    agent_id="project_forge",
                )
            return result
        return workspace.run_agent(agent_id, task, session_id)

    supervisor = AgentSupervisor(agent_queue, _run_agent_job, poll_seconds=float(os.getenv("VAIXLNS_AGENT_POLL_SECONDS", "1")))
    app.state.agent_queue = agent_queue
    app.state.agent_supervisor = supervisor

    def require_auth(authorization: str | None) -> None:
        token = os.getenv("VAIXLNS_API_TOKEN")
        if not token or not token.strip():
            raise HTTPException(status_code=503, detail="AUTHENTICATION_NOT_CONFIGURED")
        if not _authorized(authorization):
            raise HTTPException(status_code=401, detail="AUTHORIZATION_REQUIRED")

    @app.on_event("startup")
    def _configure_optional_telemetry() -> None:
        # Explicitly disabled by default; invalid enabled configuration fails startup.
        app.state.langfuse_telemetry = configure_langfuse_exporter()

    @app.on_event("startup")
    def _startup_agent_supervisor() -> None:
        if os.getenv("VAIXLNS_AGENT_RUNTIME_ENABLED", "true").lower() in {"1", "true", "yes", "on"}:
            supervisor.start()

    @app.on_event("shutdown")
    def _stop_agent_supervisor() -> None:
        supervisor.stop()

    @app.on_event("shutdown")
    def _shutdown() -> None:
        store.close()

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {
            "ok": True,
            "service": "VAIXLNS-runtime",
            "version": "1.2.0",
            "durable_store": store.verify_integrity(),
        }

    @app.get("/status")
    def status(authorization: str | None = Header(default=None)) -> dict[str, Any]:
        if os.getenv("VAIXLNS_API_TOKEN") is not None:
            require_auth(authorization)
        events = store.events()
        latest = store.latest_snapshot()
        remote = ServerConfig.from_env("vlns-control")
        return {
            "service": "VAIXLNS-runtime",
            "event_count": len(events),
            "last_event_hash": store.last_hash,
            "snapshot_id": latest.snapshot_id if latest else None,
            "remote_vlns_configured": bool(remote.enabled and remote.base_url),
        }

    @app.get("/events")
    def events(
        aggregate_id: str | None = None,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        if os.getenv("VAIXLNS_API_TOKEN") is not None:
            require_auth(authorization)
        return {
            "events": [event.to_dict() for event in store.events(aggregate_id)],
            "integrity": store.verify_integrity(),
        }

    @app.post("/events", status_code=201)
    def append_event(
        event: EventRequest,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        require_auth(authorization)
        result = store.append(**event.model_dump())
        return result.to_dict()

    @app.post("/snapshots", status_code=201)
    def save_snapshot(
        snapshot: SnapshotRequest,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        require_auth(authorization)
        result = store.save_snapshot(
            snapshot_id=snapshot.snapshot_id,
            state=snapshot.state,
            lineage=snapshot.lineage,
        )
        return result.to_dict()

    @app.post("/federation/probe")
    def federation_probe(
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        require_auth(authorization)
        config = ServerConfig.from_env("vlns-control")
        return VLNSServerClient(config).health()

    @app.get("/federation/servers")
    def federation_servers(
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        if os.getenv("VAIXLNS_API_TOKEN") is not None:
            require_auth(authorization)
        manifest = Path(__file__).resolve().parents[1] / "config" / "server_endpoints.v1.json"
        try:
            return ServerFederation.from_file(manifest).inventory()
        except FederationRegistryError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from None

    @app.post("/federation/servers/probe")
    def federation_servers_probe(
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        require_auth(authorization)
        manifest = Path(__file__).resolve().parents[1] / "config" / "server_endpoints.v1.json"
        try:
            return ServerFederation.from_file(manifest).probe_all()
        except FederationRegistryError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from None

    # Workspace dashboard and API. Reads remain local-first; all mutation routes
    # share the same configured API-token guard as the existing runtime.
    @app.get("/dashboard", response_class=HTMLResponse)
    def workspace_dashboard() -> HTMLResponse:
        dashboard_path = Path(__file__).resolve().parents[1] / "workspace" / "dashboard.html"
        try:
            return HTMLResponse(dashboard_path.read_text(encoding="utf-8"))
        except OSError:
            raise HTTPException(status_code=404, detail="WORKSPACE_DASHBOARD_NOT_INSTALLED") from None

    @app.get("/integrations/status")
    def integrations_status(authorization: str | None = Header(default=None)) -> dict[str, Any]:
        if os.getenv("VAIXLNS_API_TOKEN") is not None:
            require_auth(authorization)
        root_path = Path(__file__).resolve().parents[1]
        connector_registry = ConnectorRegistry.from_file(root_path / "integrations" / "connector-registry.json")
        connector_rows = []
        for spec in connector_registry.list():
            base_configured = bool(os.getenv(spec.base_url_env))
            token_configured = bool(os.getenv(spec.auth_token_env)) if spec.auth_token_env else False
            if not spec.enabled:
                state = "disabled"
            elif not base_configured:
                state = "configuration_missing"
            else:
                state = "configured_not_probed"
            connector_rows.append({
                "id": spec.connector_id, "name": spec.display_name, "state": state,
                "mode": spec.mode, "adapter": spec.adapter,
                "base_url_configured": base_configured,
                "auth_token_configured": token_configured,
                "allowed_methods": list(spec.methods), "allowed_paths": list(spec.allowed_paths),
            })
        provider_path = root_path / "config" / "ai_provider_connectivity.v1.json"
        provider_manifest = json.loads(provider_path.read_text(encoding="utf-8"))
        providers = [{
            "id": provider["id"], "name": provider["display_name"],
            "state": "not_connected", "admission": provider.get("admission", "unknown"),
            "auth_profiles": [{
                "id": profile["id"], "mode": profile["mode"],
                "status": profile["status"], "requires_admin_setup": profile["requires_admin_setup"],
            } for profile in provider.get("auth_profiles", [])],
        } for provider in provider_manifest.get("providers", [])]
        return {
            "connector_policy": {"default": "deny", "writes_enabled": False, "remote_probe_performed": False},
            "connectors": connector_rows,
            "providers": providers,
            "provider_manifest_status": provider_manifest.get("status", "unknown"),
        }

    @app.get("/tools/library")
    def tool_library_list(
        q: str = "",
        category: str = "",
        lifecycle: str = "",
        limit: int = 1000,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        if os.getenv("VAIXLNS_API_TOKEN") is not None:
            require_auth(authorization)
        try:
            return app.state.tool_library.list(
                query=q, category=category, lifecycle=lifecycle, limit=limit,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None

    @app.get("/tools/library/{tool_id}")
    def tool_library_detail(
        tool_id: str,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        if os.getenv("VAIXLNS_API_TOKEN") is not None:
            require_auth(authorization)
        tool = app.state.tool_library.get(tool_id)
        if tool is None:
            raise HTTPException(status_code=404, detail="TOOL_NOT_FOUND")
        return {"tool": tool.to_dict()}

    @app.post("/tools/library/execute")
    def tool_library_execute(
        request: ToolLibraryExecuteRequest,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        require_auth(authorization)
        try:
            return app.state.tool_library.execute(
                request.tool_id, request.args, request.request_id,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc).strip("'")) from None
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from None

    @app.get("/ai/providers/status")
    def ai_provider_status(authorization: str | None = Header(default=None)) -> dict[str, Any]:
        if os.getenv("VAIXLNS_API_TOKEN") is not None:
            require_auth(authorization)
        return {"providers": [LocalProvider().status()],
                "policy": {"default": "deny", "local_only": True,
                           "paid_calls_enabled": False, "automatic_fallback": False}}

    @app.post("/ai/providers/local/probe")
    def ai_provider_probe(authorization: str | None = Header(default=None)) -> dict[str, Any]:
        require_auth(authorization)
        try:
            return LocalProvider().probe()
        except ProviderUnavailable as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from None

    @app.post("/ai/infer")
    def ai_infer(request: LocalInferenceRequest, authorization: str | None = Header(default=None)) -> dict[str, Any]:
        require_auth(authorization)
        try:
            return LocalProvider().infer(request.prompt, request.model)
        except ProviderUnavailable as exc:
            code = str(exc)
            status_code = 503 if code in {"LOCAL_PROVIDER_NOT_CONFIGURED", "LOCAL_PROVIDER_UNREACHABLE"} else 422
            raise HTTPException(status_code=status_code, detail=code) from None

    @app.get("/workspace/overview")
    def workspace_overview(authorization: str | None = Header(default=None)) -> dict[str, Any]:
        if os.getenv("VAIXLNS_API_TOKEN") is not None:
            require_auth(authorization)
        return workspace.overview()

    @app.get("/workspace/sources")
    def workspace_sources(
        q: str | None = None,
        limit: int = 50,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        if os.getenv("VAIXLNS_API_TOKEN") is not None:
            require_auth(authorization)
        return {"sources": workspace.list_sources(query=q, limit=limit)}

    @app.get("/workspace/search")
    def workspace_search(
        q: str,
        limit: int = 10,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        if os.getenv("VAIXLNS_API_TOKEN") is not None:
            require_auth(authorization)
        return {"query": q, "results": workspace.search(q, limit=limit)}

    @app.post("/workspace/index/rebuild")
    def workspace_rebuild_index(
        request: WorkspaceIndexRequest,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        require_auth(authorization)
        try:
            return workspace.rebuild_index(extra_roots=request.extra_roots)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None

    @app.get("/workspace/sessions")
    def workspace_sessions(
        limit: int = 50,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        if os.getenv("VAIXLNS_API_TOKEN") is not None:
            require_auth(authorization)
        return {"sessions": workspace.list_sessions(limit=limit)}

    @app.post("/workspace/sessions", status_code=201)
    def workspace_create_session(
        request: WorkspaceSessionRequest,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        require_auth(authorization)
        try:
            session = workspace.create_session(request.title)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        return {"session": session}

    @app.get("/workspace/sessions/{session_id}")
    def workspace_session_detail(
        session_id: str,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        if os.getenv("VAIXLNS_API_TOKEN") is not None:
            require_auth(authorization)
        result = workspace.session_detail(session_id)
        if result is None:
            raise HTTPException(status_code=404, detail="SESSION_NOT_FOUND")
        return result

    @app.post("/workspace/sessions/{session_id}/messages", status_code=201)
    def workspace_add_message(
        session_id: str,
        request: WorkspaceMessageRequest,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        require_auth(authorization)
        try:
            return workspace.add_message(session_id, request.role, request.content, request.agent_id)
        except KeyError:
            raise HTTPException(status_code=404, detail="SESSION_NOT_FOUND") from None
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None

    @app.get("/workspace/agents")
    def workspace_agents(authorization: str | None = Header(default=None)) -> dict[str, Any]:
        if os.getenv("VAIXLNS_API_TOKEN") is not None:
            require_auth(authorization)
        return {"agents": workspace.list_agents()}

    @app.post("/workspace/agents/run")
    def workspace_run_agent(
        request: WorkspaceAgentRunRequest,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        require_auth(authorization)
        if request.agent_id == "project_forge":
            raise HTTPException(status_code=409, detail="USE_PROJECT_FORGE_APPROVAL_ROUTE")
        try:
            return _run_agent_job(request.agent_id, request.task, request.session_id)
        except KeyError as exc:
            code = str(exc).strip("'")
            status_code = 404 if code in {"AGENT_NOT_FOUND", "SESSION_NOT_FOUND"} else 422
            raise HTTPException(status_code=status_code, detail=code) from None
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None

    @app.get("/workspace/project-forge/status")
    def project_forge_status(authorization: str | None = Header(default=None)) -> dict[str, Any]:
        if os.getenv("VAIXLNS_API_TOKEN") is not None:
            require_auth(authorization)
        return ProjectForge.configuration_status()

    @app.get("/workspace/integration-studio/status")
    def omega_integration_studio_status(
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        """Authenticated read-only snapshot of the Ω∞ integration plan."""
        require_auth(authorization)
        try:
            report = build_omega_integration_plan()
        except OmegaPlanError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from None
        report["api"] = {
            "read_only": True,
            "provider_calls_performed": False,
            "remote_writes_performed": False,
            "execution_authority": "none",
        }
        return report

    @app.post("/workspace/project-forge/probe")
    def project_forge_probe(authorization: str | None = Header(default=None)) -> dict[str, Any]:
        """Authenticated, read-only live readiness probe; grants no execution authority."""
        require_auth(authorization)
        try:
            config = ProjectForgeConfig.from_env()
        except ProjectForgeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from None
        from intelligence.openhands_agent_server_adapter import OpenHandsAgentServerAdapter
        probe = OpenHandsAgentServerAdapter(
            base_url=config.agent_server_url,
            session_api_key=config.session_api_key,
            timeout_seconds=10,
        ).probe()
        return {
            "configuration": {
                "configured": True,
                "enabled": True,
                "sandbox_attested": True,
                "llm_model_configured": bool(config.llm_model),
                "secrets_present": True,
            },
            "agent_server": probe,
            "execution_authority": "none",
            "read_only": True,
        }

    @app.post("/workspace/project-forge", status_code=202)
    def workspace_project_forge(
        request: ProjectForgeRequest,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        require_auth(authorization)
        if not request.confirm_execution:
            raise HTTPException(status_code=409, detail="EXPLICIT_EXECUTION_CONFIRMATION_REQUIRED")
        try:
            ProjectForgeConfig.from_env()
            brief = ProjectBrief.from_mapping(request.model_dump(exclude={"confirm_execution"}))
        except ProjectForgeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from None
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        session = workspace.create_session("Project Forge: " + brief.name)
        payload = {
            "name": brief.name, "objective": brief.objective,
            "features": list(brief.features),
            "acceptance_criteria": list(brief.acceptance_criteria),
            "preferred_stack": list(brief.preferred_stack),
            "constraints": list(brief.constraints),
        }
        task = agent_queue.enqueue(
            "project_forge", json.dumps(payload, ensure_ascii=False, sort_keys=True),
            session_id=session["id"], max_attempts=1,
        )
        workspace.add_message(
            session["id"], "user",
            "Approved Project Forge execution for: " + brief.name,
            agent_id="project_forge",
        )
        return {
            "task": task,
            "session": session,
            "project": {"name": brief.name, "slug": brief.slug},
            "authority": "explicit_single_task_approval",
            "merge_or_deploy": False,
        }

    @app.get("/workspace/tasks")
    def workspace_tasks(limit: int = 50, authorization: str | None = Header(default=None)) -> dict[str, Any]:
        if os.getenv("VAIXLNS_API_TOKEN") is not None:
            require_auth(authorization)
        return {"tasks": agent_queue.list(limit=limit)}

    @app.post("/workspace/tasks", status_code=202)
    def workspace_enqueue_task(request: WorkspaceAgentRunRequest, authorization: str | None = Header(default=None)) -> dict[str, Any]:
        require_auth(authorization)
        if request.agent_id == "project_forge":
            raise HTTPException(status_code=409, detail="USE_PROJECT_FORGE_APPROVAL_ROUTE")
        if request.agent_id not in {a["id"] for a in workspace.list_agents()}:
            raise HTTPException(status_code=404, detail="AGENT_NOT_FOUND")
        if request.session_id and workspace.session_detail(request.session_id) is None:
            raise HTTPException(status_code=404, detail="SESSION_NOT_FOUND")
        try:
            return {"task": agent_queue.enqueue(request.agent_id, request.task, request.session_id)}
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None

    @app.get("/workspace/tasks/{task_id}")
    def workspace_task_detail(task_id: str, authorization: str | None = Header(default=None)) -> dict[str, Any]:
        if os.getenv("VAIXLNS_API_TOKEN") is not None:
            require_auth(authorization)
        job = agent_queue.get(task_id)
        if job is None:
            raise HTTPException(status_code=404, detail="TASK_NOT_FOUND")
        return {"task": job}

    @app.get("/workspace/runtime")
    def workspace_runtime_status(authorization: str | None = Header(default=None)) -> dict[str, Any]:
        if os.getenv("VAIXLNS_API_TOKEN") is not None:
            require_auth(authorization)
        jobs = agent_queue.list(limit=200)
        return {
            "supervisor_running": supervisor.running,
            "processed": supervisor.processed,
            "last_error": supervisor.last_error,
            "queue": {state: sum(1 for job in jobs if job["status"] == state) for state in ("queued", "running", "succeeded", "failed")},
            "handler_mode": "local_analysis_plus_approval_gated_project_forge",
            "project_forge": ProjectForge.configuration_status(),
            "paid_calls_enabled": bool(os.getenv("VX_OPENHANDS_LLM_API_KEY")),
        }

    def _system_integrator_audit(authorization: str | None) -> dict[str, Any]:
        integrations_snapshot = integrations_status(authorization)
        providers_snapshot = ai_provider_status(authorization)
        jobs = agent_queue.list(limit=200)
        runtime_snapshot = {
            "supervisor_running": supervisor.running,
            "processed": supervisor.processed,
            "last_error": supervisor.last_error,
            "queue": {state: sum(1 for job in jobs if job["status"] == state)
                      for state in ("queued", "running", "succeeded", "failed")},
            "handler_mode": "bounded_local_workspace_analysis",
            "paid_calls_enabled": False,
        }
        return audit_system(
            root, integrations_snapshot, providers_snapshot,
            workspace.overview(), runtime_snapshot, workspace.list_agents(),
        )

    @app.get("/workspace/integrator/audit")
    def workspace_integrator_audit(authorization: str | None = Header(default=None)) -> dict[str, Any]:
        if os.getenv("VAIXLNS_API_TOKEN") is not None:
            require_auth(authorization)
        return _system_integrator_audit(authorization)

    @app.post("/workspace/integrator/complete")
    def workspace_integrator_complete(
        session_id: str | None = None,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        require_auth(authorization)
        agents = workspace.list_agents()
        completion = complete_safe_gaps(workspace, agents, session_id=session_id)
        return {
            "completion": completion,
            "audit": _system_integrator_audit(authorization),
        }


    # Chat-native intake: natural-language prompt + one authorized public URL.
    @app.post("/workspace/clone/from-chat", status_code=201)
    def clone_from_chat(
        request: ChatCloneRequest,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        require_auth(authorization)
        try:
            return capture_from_chat(
                request.prompt, root, authorized=request.authorized,
                respect_robots=request.respect_robots,
            )
        except ChatIntakeError as exc:
            code = exc.code
            status_code = 403 if code == "EXPLICIT_SOURCE_AUTHORIZATION_REQUIRED" else 422
            raise HTTPException(status_code=status_code, detail=code) from None

    @app.get("/chat", response_class=HTMLResponse)
    def deep_chat() -> HTMLResponse:
        chat_path = Path(__file__).resolve().parents[1] / "workspace" / "chat.html"
        try:
            return HTMLResponse(chat_path.read_text(encoding="utf-8"))
        except OSError:
            raise HTTPException(status_code=404, detail="DEEP_CHAT_NOT_INSTALLED") from None

    # Repository IDE. Files are read through a strict text allowlist; edits are
    # staged as durable drafts and only applied through an authenticated action.
    @app.get("/ide", response_class=HTMLResponse)
    def repository_ide() -> HTMLResponse:
        ide_path = Path(__file__).resolve().parents[1] / "workspace" / "ide.html"
        try:
            return HTMLResponse(ide_path.read_text(encoding="utf-8"))
        except OSError:
            raise HTTPException(status_code=404, detail="REPOSITORY_IDE_NOT_INSTALLED") from None

    @app.get("/workspace/editor/tree")
    def editor_tree(
        q: str | None = None,
        limit: int = 300,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        if os.getenv("VAIXLNS_API_TOKEN") is not None:
            require_auth(authorization)
        try:
            return {"files": editor.list_files(query=q, limit=limit), "root": str(root)}
        except EditorError as exc:
            raise HTTPException(status_code=422, detail=exc.code) from None

    @app.get("/workspace/editor/file")
    def editor_read_file(
        path: str,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        if os.getenv("VAIXLNS_API_TOKEN") is not None:
            require_auth(authorization)
        try:
            return editor.read_file(path)
        except EditorError as exc:
            status_code = 404 if exc.code == "FILE_NOT_FOUND" else 422
            raise HTTPException(status_code=status_code, detail=exc.code) from None

    @app.get("/workspace/editor/drafts")
    def editor_list_drafts(
        limit: int = 50,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        if os.getenv("VAIXLNS_API_TOKEN") is not None:
            require_auth(authorization)
        return {"drafts": editor.list_drafts(limit=limit)}

    @app.post("/workspace/editor/drafts", status_code=201)
    def editor_create_draft(
        request: EditorDraftRequest,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        require_auth(authorization)
        try:
            return {"draft": editor.create_draft(
                request.path, request.content, request.expected_sha
            )}
        except EditorError as exc:
            status_code = 409 if exc.code == "FILE_CHANGED_SINCE_OPEN" else 422
            raise HTTPException(status_code=status_code, detail=exc.code) from None

    @app.post("/workspace/editor/drafts/{draft_id}/apply")
    def editor_apply_draft(
        draft_id: str,
        authorization: str | None = Header(default=None),
    ) -> dict[str, Any]:
        require_auth(authorization)
        try:
            return {"result": editor.apply_draft(draft_id)}
        except EditorError as exc:
            if exc.code == "DRAFT_NOT_FOUND":
                status_code = 404
            elif exc.code in {"FILE_CHANGED_SINCE_DRAFT", "DRAFT_NOT_PENDING"}:
                status_code = 409
            else:
                status_code = 422
            raise HTTPException(status_code=status_code, detail=exc.code) from None

    return app


app = create_app()
