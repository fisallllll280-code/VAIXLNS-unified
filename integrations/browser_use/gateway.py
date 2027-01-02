"""Fail-closed gateway for an isolated Browser Use worker.

The upstream Browser Use agent executes model-generated Python in a persistent REPL.
It MUST NOT run inside the VAIXLNS API process. This gateway only forwards tasks to
a separately isolated worker after its health contract confirms sandbox + read-only
enforcement. No worker means no execution.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_DOMAIN = re.compile(r"^(?=.{1,253}$)(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,63}$")
_MAX_TASK = 4000


class BrowserUseError(ValueError):
    def __init__(self, code: str, status_code: int = 422):
        super().__init__(code)
        self.code = code
        self.status_code = status_code


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def validate_domains(domains: list[str]) -> list[str]:
    if not domains or len(domains) > 10:
        raise BrowserUseError("ONE_TO_TEN_EXPLICIT_DOMAINS_REQUIRED")
    cleaned: list[str] = []
    for domain in domains:
        value = domain.strip().lower().rstrip(".")
        if not _DOMAIN.fullmatch(value) or "*" in value:
            raise BrowserUseError("INVALID_OR_WILDCARD_DOMAIN")
        if value not in cleaned:
            cleaned.append(value)
    return cleaned


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class BrowserUseGateway:
    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path) as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS browser_tasks (
                    task_id TEXT PRIMARY KEY,
                    task TEXT NOT NULL,
                    domains_json TEXT NOT NULL,
                    state TEXT NOT NULL,
                    worker_task_id TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    result_json TEXT
                )
            """)

    def _worker_config(self) -> tuple[str, str] | None:
        base = os.getenv("VAIXLNS_BROWSER_WORKER_URL", "").strip().rstrip("/")
        token = os.getenv("VAIXLNS_BROWSER_WORKER_TOKEN", "").strip()
        if not base or not token:
            return None
        parsed = urllib.parse.urlparse(base)
        loopback = parsed.hostname in {"127.0.0.1", "localhost", "::1"}
        if parsed.scheme != "https" and not (parsed.scheme == "http" and loopback):
            raise BrowserUseError("WORKER_URL_MUST_USE_HTTPS_OR_LOOPBACK", 503)
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise BrowserUseError("INVALID_WORKER_URL", 503)
        return base, token

    def status(self) -> dict[str, Any]:
        try:
            config = self._worker_config()
        except BrowserUseError as exc:
            return {
                "integration": "browser-use",
                "upstream": "https://github.com/browser-use/browser-use",
                "upstream_version_pin": "1.0.12",
                "license": "MIT",
                "worker_configured": False,
                "execution_enabled": False,
                "state": "CONFIGURATION_REJECTED",
                "configuration_error": exc.code,
                "required_worker_controls": [],
                "policy": {"default": "deny", "mode": "read_only", "writes": False},
                "note": "Worker URL configuration is invalid; execution remains blocked.",
            }
        return {
            "integration": "browser-use",
            "upstream": "https://github.com/browser-use/browser-use",
            "upstream_version_pin": "1.0.12",
            "license": "MIT",
            "worker_configured": bool(config),
            "execution_enabled": False,
            "state": "WORKER_CONFIGURED_UNVERIFIED" if config else "BLOCKED_SANDBOX_REQUIRED",
            "required_worker_controls": [
                "isolated_container_no_host_mounts",
                "read_only_browser_policy_enforced_by_worker",
                "explicit_domain_allowlist_enforced",
                "no_saved_personal_browser_profile",
                "bounded_runtime_and_network_egress",
                "audit_receipt_with_worker_version",
            ],
            "policy": {
                "default": "deny",
                "mode": "read_only",
                "max_steps": 12,
                "max_domains": 10,
                "writes": False,
                "form_submission": False,
                "purchases": False,
                "account_changes": False,
                "credential_injection": False,
            },
            "note": "Worker configuration alone is not proof of isolation or policy enforcement.",
        }

    def _request_worker(self, method: str, url: str, token: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = urllib.request.Request(
            url, data=body, method=method,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json",
                     "Content-Type": "application/json"},
        )
        try:
            opener = urllib.request.build_opener(_NoRedirect)
            with opener.open(request, timeout=8) as response:
                if response.status != 200:
                    raise BrowserUseError("WORKER_UNHEALTHY", 503)
                raw = response.read(64_001)
                if len(raw) > 64_000:
                    raise BrowserUseError("WORKER_RESPONSE_TOO_LARGE", 503)
                data = json.loads(raw.decode("utf-8"))
                if not isinstance(data, dict):
                    raise BrowserUseError("INVALID_WORKER_RESPONSE", 503)
                return data
        except BrowserUseError:
            raise
        except (urllib.error.URLError, TimeoutError, ValueError, UnicodeError):
            raise BrowserUseError("WORKER_UNREACHABLE_OR_INVALID", 503) from None

    def verify_worker(self) -> dict[str, Any]:
        config = self._worker_config()
        if not config:
            return {"verified": False, "state": "BLOCKED_SANDBOX_REQUIRED"}
        base, token = config
        health = self._request_worker("GET", base + "/health", token)
        verified = (
            health.get("ok") is True
            and health.get("sandbox_enforced") is True
            and health.get("read_only_enforced") is True
            and health.get("domain_allowlist_enforced") is True
            and isinstance(health.get("worker_version"), str)
        )
        return {
            "verified": verified,
            "state": "WORKER_VERIFIED" if verified else "WORKER_CONTRACT_FAILED",
            "worker_version": health.get("worker_version"),
            "capabilities": {
                "sandbox_enforced": health.get("sandbox_enforced") is True,
                "read_only_enforced": health.get("read_only_enforced") is True,
                "domain_allowlist_enforced": health.get("domain_allowlist_enforced") is True,
            },
        }

    def submit(self, task: str, domains: list[str], max_steps: int = 12) -> dict[str, Any]:
        task = task.strip()
        if not task or len(task) > _MAX_TASK:
            raise BrowserUseError("TASK_LENGTH_MUST_BE_1_TO_4000")
        if max_steps < 1 or max_steps > 12:
            raise BrowserUseError("MAX_STEPS_MUST_BE_1_TO_12")
        allowlist = validate_domains(domains)
        config = self._worker_config()
        if not config:
            raise BrowserUseError("BROWSER_WORKER_NOT_CONFIGURED", 503)
        base, token = config
        verified = self.verify_worker()
        if not verified.get("verified"):
            raise BrowserUseError("BROWSER_WORKER_SECURITY_CONTRACT_NOT_VERIFIED", 503)

        import uuid
        task_id = str(uuid.uuid4())
        now = _utc_now()
        with sqlite3.connect(self.db_path) as db:
            db.execute(
                "INSERT INTO browser_tasks VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (task_id, task, json.dumps(allowlist), "SUBMITTING", None, now, now, None),
            )
        try:
            result = self._request_worker("POST", base + "/v1/tasks", token, {
                "task_id": task_id,
                "task": task,
                "allowed_domains": allowlist,
                "policy": "READ_ONLY",
                "max_steps": max_steps,
                "allow_form_submission": False,
                "allow_downloads": False,
                "allow_credential_access": False,
            })
            worker_task_id = result.get("task_id")
            if not isinstance(worker_task_id, str) or not worker_task_id:
                raise BrowserUseError("WORKER_DID_NOT_RETURN_TASK_ID", 503)
            state = "ACCEPTED_BY_VERIFIED_WORKER"
            safe_result = {"worker_state": result.get("state", "accepted"), "worker_version": verified.get("worker_version")}
        except Exception:
            with sqlite3.connect(self.db_path) as db:
                db.execute("UPDATE browser_tasks SET state=?, updated_at=? WHERE task_id=?",
                           ("SUBMISSION_FAILED", _utc_now(), task_id))
            raise
        with sqlite3.connect(self.db_path) as db:
            db.execute(
                "UPDATE browser_tasks SET state=?, worker_task_id=?, updated_at=?, result_json=? WHERE task_id=?",
                (state, worker_task_id, _utc_now(), json.dumps(safe_result), task_id),
            )
        return {"task": self.get_task(task_id)}

    def list_tasks(self, limit: int = 50) -> list[dict[str, Any]]:
        limit = max(1, min(limit, 100))
        with sqlite3.connect(self.db_path) as db:
            rows = db.execute(
                "SELECT task_id, task, domains_json, state, worker_task_id, created_at, updated_at, result_json "
                "FROM browser_tasks ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [self._row(row) for row in rows]

    def get_task(self, task_id: str) -> dict[str, Any] | None:
        with sqlite3.connect(self.db_path) as db:
            row = db.execute(
                "SELECT task_id, task, domains_json, state, worker_task_id, created_at, updated_at, result_json "
                "FROM browser_tasks WHERE task_id=?", (task_id,)
            ).fetchone()
        return self._row(row) if row else None

    @staticmethod
    def _row(row: tuple[Any, ...]) -> dict[str, Any]:
        return {
            "task_id": row[0], "task": row[1], "allowed_domains": json.loads(row[2]),
            "state": row[3], "worker_task_id": row[4], "created_at": row[5],
            "updated_at": row[6], "result": json.loads(row[7]) if row[7] else None,
        }
