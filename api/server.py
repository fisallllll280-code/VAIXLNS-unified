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
    supervisor = AgentSupervisor(agent_queue, workspace.run_agent, poll_seconds=float(os.getenv("VAIXLNS_AGENT_POLL_SECONDS", "1")))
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
