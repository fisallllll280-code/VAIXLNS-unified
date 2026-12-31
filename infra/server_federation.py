"""Authenticated, metadata-only server federation registry.

Nodes can enroll and heartbeat. This module deliberately does not expose remote
shell, arbitrary task execution, file access, or deployment capabilities.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime) -> str:
    return value.isoformat()


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class NodeEnroll(BaseModel):
    node_id: str = Field(min_length=3, max_length=100, pattern=r"^[a-zA-Z0-9._:-]+$")
    display_name: str = Field(min_length=1, max_length=120)
    operating_system: str = Field(min_length=1, max_length=80)
    architecture: str = Field(min_length=1, max_length=80)
    runtime_version: str = Field(min_length=1, max_length=80)
    capabilities: list[str] = Field(default_factory=list, max_length=30)


class NodeHeartbeat(BaseModel):
    status: str = Field(default="healthy", pattern=r"^(healthy|degraded)$")
    runtime_version: str | None = Field(default=None, max_length=80)
    capabilities: list[str] | None = Field(default=None, max_length=30)


class FederationRegistry:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS federation_nodes (
              node_id TEXT PRIMARY KEY, display_name TEXT NOT NULL,
              operating_system TEXT NOT NULL, architecture TEXT NOT NULL,
              runtime_version TEXT NOT NULL, capabilities_json TEXT NOT NULL,
              token_sha256 TEXT NOT NULL, enrolled_at TEXT NOT NULL,
              last_seen_at TEXT, reported_status TEXT NOT NULL DEFAULT 'unknown',
              revoked INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS federation_events (
              sequence INTEGER PRIMARY KEY AUTOINCREMENT, node_id TEXT NOT NULL,
              event_type TEXT NOT NULL, occurred_at TEXT NOT NULL, details_json TEXT NOT NULL
            );
            """)

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        return db

    def enroll(self, data: NodeEnroll) -> str:
        token = secrets.token_urlsafe(36)
        now = _iso(_now())
        import json
        with self._connect() as db:
            if db.execute("SELECT 1 FROM federation_nodes WHERE node_id=?", (data.node_id,)).fetchone():
                raise ValueError("NODE_ID_ALREADY_EXISTS")
            db.execute("""INSERT INTO federation_nodes
              (node_id,display_name,operating_system,architecture,runtime_version,
               capabilities_json,token_sha256,enrolled_at,last_seen_at,reported_status)
              VALUES(?,?,?,?,?,?,?,?,NULL,'enrolled')""",
              (data.node_id, data.display_name, data.operating_system, data.architecture,
               data.runtime_version, json.dumps(data.capabilities), _token_hash(token), now))
            db.execute("INSERT INTO federation_events(node_id,event_type,occurred_at,details_json) VALUES(?,?,?,?)",
                       (data.node_id, "node.enrolled", now, "{}"))
        return token

    def authenticate(self, node_id: str, token: str) -> bool:
        with self._connect() as db:
            row = db.execute("SELECT token_sha256,revoked FROM federation_nodes WHERE node_id=?", (node_id,)).fetchone()
        return bool(row and not row["revoked"] and hmac.compare_digest(row["token_sha256"], _token_hash(token)))

    def heartbeat(self, node_id: str, status: str, runtime_version: str | None, capabilities: list[str] | None) -> dict[str, Any]:
        import json
        now = _iso(_now())
        with self._connect() as db:
            row = db.execute("SELECT runtime_version,capabilities_json FROM federation_nodes WHERE node_id=? AND revoked=0", (node_id,)).fetchone()
            if not row:
                raise KeyError("NODE_NOT_FOUND")
            version = runtime_version or row["runtime_version"]
            caps = capabilities if capabilities is not None else json.loads(row["capabilities_json"])
            db.execute("UPDATE federation_nodes SET last_seen_at=?,reported_status=?,runtime_version=?,capabilities_json=? WHERE node_id=?",
                       (now, status, version, json.dumps(caps), node_id))
            db.execute("INSERT INTO federation_events(node_id,event_type,occurred_at,details_json) VALUES(?,?,?,?)",
                       (node_id, "node.heartbeat", now, json.dumps({"status": status, "runtime_version": version})))
        return {"node_id": node_id, "accepted": True, "last_seen_at": now}

    def list_nodes(self) -> list[dict[str, Any]]:
        import json
        now = _now()
        with self._connect() as db:
            rows = db.execute("SELECT * FROM federation_nodes ORDER BY enrolled_at").fetchall()
        result = []
        for row in rows:
            seen = datetime.fromisoformat(row["last_seen_at"]) if row["last_seen_at"] else None
            live = bool(seen and now - seen <= timedelta(seconds=90) and not row["revoked"])
            result.append({
                "node_id": row["node_id"], "display_name": row["display_name"],
                "operating_system": row["operating_system"], "architecture": row["architecture"],
                "runtime_version": row["runtime_version"], "capabilities": json.loads(row["capabilities_json"]),
                "enrolled_at": row["enrolled_at"], "last_seen_at": row["last_seen_at"],
                "reported_status": row["reported_status"],
                "connectivity": "online" if live else ("revoked" if row["revoked"] else "offline"),
                "execution_enabled": False,
            })
        return result

    def revoke(self, node_id: str) -> bool:
        now = _iso(_now())
        with self._connect() as db:
            cur = db.execute("UPDATE federation_nodes SET revoked=1 WHERE node_id=? AND revoked=0", (node_id,))
            if cur.rowcount:
                db.execute("INSERT INTO federation_events(node_id,event_type,occurred_at,details_json) VALUES(?,?,?,?)",
                           (node_id, "node.revoked", now, "{}"))
            return bool(cur.rowcount)


def create_federation_router(db_path: str | Path) -> APIRouter:
    router = APIRouter(prefix="/federation", tags=["server-federation"])
    registry = FederationRegistry(db_path)

    def admin_auth(authorization: str | None) -> None:
        expected = os.getenv("VAIXLNS_API_TOKEN", "")
        supplied = authorization.removeprefix("Bearer ").strip() if authorization and authorization.startswith("Bearer ") else ""
        if not expected or not hmac.compare_digest(expected, supplied):
            raise HTTPException(status_code=401, detail="AUTHORIZATION_REQUIRED")

    @router.post("/nodes/enroll", status_code=201)
    def enroll(request: NodeEnroll, authorization: str | None = Header(default=None)):
        admin_auth(authorization)
        try:
            token = registry.enroll(request)
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from None
        return {"node_id": request.node_id, "node_token": token, "token_delivery": "shown_once",
                "execution_enabled": False, "next_step": "Store the token securely on the node and send authenticated heartbeats."}

    @router.post("/nodes/{node_id}/heartbeat")
    def heartbeat(node_id: str, request: NodeHeartbeat, authorization: str | None = Header(default=None)):
        supplied = authorization.removeprefix("Bearer ").strip() if authorization and authorization.startswith("Bearer ") else ""
        if not registry.authenticate(node_id, supplied):
            raise HTTPException(status_code=401, detail="NODE_AUTHORIZATION_REQUIRED")
        try:
            return registry.heartbeat(node_id, request.status, request.runtime_version, request.capabilities)
        except KeyError:
            raise HTTPException(status_code=404, detail="NODE_NOT_FOUND") from None

    @router.get("/nodes")
    def nodes(authorization: str | None = Header(default=None)):
        admin_auth(authorization)
        return {"nodes": registry.list_nodes(), "execution_enabled": False,
                "policy": "registration_and_heartbeat_only"}

    @router.post("/nodes/{node_id}/revoke")
    def revoke(node_id: str, authorization: str | None = Header(default=None)):
        admin_auth(authorization)
        if not registry.revoke(node_id):
            raise HTTPException(status_code=404, detail="ACTIVE_NODE_NOT_FOUND")
        return {"node_id": node_id, "revoked": True}

    return router
