"""Durable, local-first worker runtime for bounded workspace agents."""
from __future__ import annotations
from datetime import datetime, timezone
import json, sqlite3, threading, uuid
from pathlib import Path
from contextlib import contextmanager
from typing import Any, Callable

def _now():
    return datetime.now(timezone.utc).isoformat()

class DurableAgentQueue:
    def __init__(self, path: str | Path, max_attempts: int = 3):
        self.path=Path(path); self.path.parent.mkdir(parents=True,exist_ok=True)
        self.max_attempts=max(1,int(max_attempts)); self._lock=threading.RLock()
        with self._connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS agent_jobs (id TEXT PRIMARY KEY, agent_id TEXT NOT NULL, task TEXT NOT NULL, session_id TEXT, status TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0, max_attempts INTEGER NOT NULL, result_json TEXT, error TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, started_at TEXT, completed_at TEXT)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_agent_jobs_status_created ON agent_jobs(status,created_at)")
            now = _now()
            interrupted = db.execute(
                "SELECT id,attempts,max_attempts FROM agent_jobs WHERE status='running'"
            ).fetchall()
            for row in interrupted:
                status = "queued" if row["attempts"] < row["max_attempts"] else "failed"
                error = None if status == "queued" else "WORKER_RESTARTED_AFTER_FINAL_ATTEMPT"
                completed_at = now if status == "failed" else None
                db.execute(
                    "UPDATE agent_jobs SET status=?,error=?,updated_at=?,started_at=NULL,completed_at=? WHERE id=?",
                    (status, error, now, completed_at, row["id"]),
                )
    @contextmanager
    def _connect(self):
        db=sqlite3.connect(self.path,timeout=30,check_same_thread=False)
        try:
            db.row_factory=sqlite3.Row
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("PRAGMA synchronous=FULL")
            with db:
                yield db
        finally:
            db.close()
    def enqueue(self, agent_id: str, task: str, session_id: str | None = None, max_attempts: int | None = None) -> dict[str,Any]:
        agent_id=agent_id.strip(); task=task.strip()
        if not agent_id: raise ValueError("AGENT_ID_REQUIRED")
        if not task: raise ValueError("TASK_REQUIRED")
        if len(task)>4000: raise ValueError("TASK_TOO_LONG")
        attempts_limit = self.max_attempts if max_attempts is None else int(max_attempts)
        if attempts_limit < 1 or attempts_limit > self.max_attempts: raise ValueError("MAX_ATTEMPTS_OUT_OF_RANGE")
        job_id,now=str(uuid.uuid4()),_now()
        with self._lock,self._connect() as db:
            db.execute("INSERT INTO agent_jobs(id,agent_id,task,session_id,status,attempts,max_attempts,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?)",(job_id,agent_id,task,session_id,"queued",0,attempts_limit,now,now))
        return self.get(job_id)
    def claim(self):
        with self._lock,self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute(
                "SELECT * FROM agent_jobs WHERE status='queued' AND attempts<max_attempts ORDER BY created_at,id LIMIT 1"
            ).fetchone()
            if row is None: db.commit(); return None
            now=_now()
            db.execute("UPDATE agent_jobs SET status='running',attempts=attempts+1,started_at=?,updated_at=? WHERE id=? AND status='queued'",(now,now,row["id"]))
            db.commit()
        return self.get(row["id"])
    def complete(self, job_id: str, result: dict[str,Any]):
        now=_now()
        with self._lock,self._connect() as db:
            db.execute("UPDATE agent_jobs SET status='succeeded',result_json=?,error=NULL,completed_at=?,updated_at=? WHERE id=? AND status='running'",(json.dumps(result,ensure_ascii=False,sort_keys=True),now,now,job_id))
        return self.get(job_id)
    def fail(self, job_id: str, error: str):
        now=_now()
        with self._lock,self._connect() as db:
            row=db.execute("SELECT attempts,max_attempts FROM agent_jobs WHERE id=?",(job_id,)).fetchone()
            if row is None:return None
            status="queued" if row["attempts"]<row["max_attempts"] else "failed"
            db.execute("UPDATE agent_jobs SET status=?,error=?,updated_at=?,started_at=NULL,completed_at=CASE WHEN ?='failed' THEN ? ELSE NULL END WHERE id=?",(status,error[:2000],now,status,now,job_id))
        return self.get(job_id)
    def get(self, job_id: str):
        with self._connect() as db: row=db.execute("SELECT * FROM agent_jobs WHERE id=?",(job_id,)).fetchone()
        return self._serialize(row) if row else None
    def list(self, limit: int = 50):
        with self._connect() as db: rows=db.execute("SELECT * FROM agent_jobs ORDER BY created_at DESC,id DESC LIMIT ?",(max(1,min(int(limit),200)),)).fetchall()
        return [self._serialize(row) for row in rows]
    @staticmethod
    def _serialize(row):
        item=dict(row); item["result"]=json.loads(item.pop("result_json")) if item.get("result_json") else None
        return item

class AgentSupervisor:
    def __init__(self, queue: DurableAgentQueue, handler: Callable, poll_seconds: float = 1.0):
        self.queue=queue; self.handler=handler; self.poll_seconds=max(.1,poll_seconds)
        self._stop=threading.Event(); self._thread=None; self.last_error=None; self.processed=0
    @property
    def running(self):
        return bool(self._thread and self._thread.is_alive() and not self._stop.is_set())
    def start(self):
        if self.running:return
        self._stop.clear(); self._thread=threading.Thread(target=self._serve,name="vaixlns-agent-supervisor",daemon=True); self._thread.start()
    def stop(self, timeout: float = 5.0):
        self._stop.set()
        if self._thread:self._thread.join(timeout=timeout)
    def _serve(self):
        while not self._stop.is_set():
            job=self.queue.claim()
            if job is None:self._stop.wait(self.poll_seconds); continue
            try:
                result=self.handler(job["agent_id"],job["task"],job["session_id"])
                self.queue.complete(job["id"],result); self.processed+=1; self.last_error=None
            except Exception as exc:
                self.last_error=str(exc)[:2000]; self.queue.fail(job["id"],self.last_error)
