"""Governed repository editor with durable drafts and optimistic concurrency."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path, PurePosixPath
import re
import sqlite3
import tempfile
import uuid
from datetime import datetime, timezone
from typing import Any


MAX_FILE_BYTES = 512_000
MAX_TREE_ITEMS = 1_000
ALLOWED_SUFFIXES = {
    ".py", ".pyi", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs",
    ".html", ".htm", ".css", ".scss", ".json", ".jsonc", ".md",
    ".mdx", ".txt", ".yaml", ".yml", ".toml", ".ini", ".cfg",
    ".sh", ".bash", ".sql", ".xml", ".svg", ".vxsl", ".gitignore",
}
ALLOWED_NAMES = {".gitignore", ".dockerignore", ".editorconfig"}
BLOCKED_NAMES = {
    ".env", ".env.local", ".env.production", ".env.development",
    "id_rsa", "id_ed25519", "credentials.json", "secrets.json",
}
BLOCKED_DIRS = {
    ".git", "__pycache__", ".venv", "venv", "node_modules", "dist",
    "build", ".next", ".tox", ".pytest_cache", "coverage", ".mypy_cache",
    ".ruff_cache",
}
LANGUAGES = {
    ".py": "python", ".pyi": "python", ".js": "javascript",
    ".jsx": "javascript", ".mjs": "javascript", ".cjs": "javascript",
    ".ts": "typescript", ".tsx": "typescript", ".html": "html",
    ".htm": "html", ".css": "css", ".scss": "scss", ".json": "json",
    ".jsonc": "json", ".md": "markdown", ".mdx": "markdown",
    ".yaml": "yaml", ".yml": "yaml", ".toml": "ini", ".sql": "sql",
    ".xml": "xml", ".svg": "xml", ".sh": "shell", ".bash": "shell",
}
DRAFT_ID_RE = re.compile(r"^drf_[a-f0-9]{20}$")


class EditorError(ValueError):
    """Stable, user-safe editor error code."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


class WorkspaceEditor:
    """Read allowlisted repository text and apply reviewed, durable file drafts."""

    def __init__(self, db_path: str | Path, repo_root: str | Path):
        self.db_path = Path(db_path)
        self.repo_root = Path(repo_root).resolve()
        if not self.repo_root.is_dir():
            raise EditorError("WORKSPACE_ROOT_NOT_FOUND")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.db_path, timeout=10)
        db.row_factory = sqlite3.Row
        return db

    def _initialize(self) -> None:
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS editor_drafts (
                    id TEXT PRIMARY KEY,
                    path TEXT NOT NULL,
                    base_sha TEXT NOT NULL,
                    base_content TEXT NOT NULL,
                    proposed_content TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    applied_at TEXT,
                    applied_sha TEXT
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS idx_editor_drafts_created ON editor_drafts(created_at DESC)")

    def _path(self, relative_path: str) -> Path:
        if not isinstance(relative_path, str) or not relative_path or len(relative_path) > 512:
            raise EditorError("FILE_PATH_INVALID")
        if "\\" in relative_path or "\x00" in relative_path:
            raise EditorError("FILE_PATH_INVALID")
        pure = PurePosixPath(relative_path)
        if pure.is_absolute() or any(part in {"", ".", ".."} for part in pure.parts):
            raise EditorError("FILE_PATH_INVALID")
        if any(part.lower() in BLOCKED_DIRS for part in pure.parts):
            raise EditorError("FILE_PATH_BLOCKED")
        name = pure.name.lower()
        if name in BLOCKED_NAMES or name.startswith(".env."):
            raise EditorError("SENSITIVE_FILE_BLOCKED")
        suffix = Path(name).suffix.lower()
        if suffix not in ALLOWED_SUFFIXES and name not in ALLOWED_NAMES:
            raise EditorError("FILE_TYPE_NOT_ALLOWED")
        candidate = self.repo_root.joinpath(*pure.parts)
        resolved = candidate.resolve(strict=False)
        if not resolved.is_relative_to(self.repo_root):
            raise EditorError("FILE_PATH_OUTSIDE_WORKSPACE")
        current = self.repo_root
        for part in pure.parts:
            current = current / part
            if current.is_symlink():
                raise EditorError("SYMLINK_PATH_BLOCKED")
        return candidate

    def list_files(self, query: str | None = None, limit: int = 300) -> list[dict[str, Any]]:
        limit = max(1, min(int(limit), MAX_TREE_ITEMS))
        needle = (query or "").strip().lower()[:200]
        results: list[dict[str, Any]] = []
        for current, dirs, filenames in os.walk(self.repo_root, followlinks=False):
            base = Path(current)
            dirs[:] = sorted(
                name for name in dirs
                if name.lower() not in BLOCKED_DIRS and not (base / name).is_symlink()
            )
            for filename in sorted(filenames):
                path = base / filename
                if path.is_symlink():
                    continue
                rel = path.relative_to(self.repo_root).as_posix()
                try:
                    self._path(rel)
                    stat = path.stat()
                    if not path.is_file() or stat.st_size > MAX_FILE_BYTES:
                        continue
                except (EditorError, OSError):
                    continue
                if needle and needle not in rel.lower():
                    continue
                results.append({
                    "path": rel,
                    "bytes": stat.st_size,
                    "modified_at": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
                    "language": LANGUAGES.get(path.suffix.lower(), "plaintext"),
                })
                if len(results) >= limit:
                    return results
        return results

    def read_file(self, relative_path: str) -> dict[str, Any]:
        path = self._path(relative_path)
        if not path.is_file():
            raise EditorError("FILE_NOT_FOUND")
        try:
            raw = path.read_bytes()
        except OSError:
            raise EditorError("FILE_READ_FAILED") from None
        if len(raw) > MAX_FILE_BYTES:
            raise EditorError("FILE_TOO_LARGE")
        try:
            content = raw.decode("utf-8")
        except UnicodeDecodeError:
            raise EditorError("FILE_NOT_UTF8_TEXT") from None
        if "-----BEGIN " in content and "PRIVATE KEY-----" in content:
            raise EditorError("PRIVATE_KEY_CONTENT_BLOCKED")
        return {
            "path": relative_path,
            "content": content,
            "sha256": _digest(raw),
            "bytes": len(raw),
            "language": LANGUAGES.get(path.suffix.lower(), "plaintext"),
        }

    def create_draft(self, relative_path: str, content: str, expected_sha: str) -> dict[str, Any]:
        path = self._path(relative_path)
        if not isinstance(content, str) or len(content.encode("utf-8")) > MAX_FILE_BYTES:
            raise EditorError("DRAFT_CONTENT_TOO_LARGE")
        if path.exists() and not path.is_file():
            raise EditorError("TARGET_NOT_A_FILE")
        if path.exists():
            current_raw = path.read_bytes()
            current_sha = _digest(current_raw)
            try:
                base_content = current_raw.decode("utf-8")
            except UnicodeDecodeError:
                raise EditorError("FILE_NOT_UTF8_TEXT") from None
        else:
            current_sha = ""
            base_content = ""
        if expected_sha != current_sha:
            raise EditorError("FILE_CHANGED_SINCE_OPEN")
        draft_id = "drf_" + uuid.uuid4().hex[:20]
        now = _utcnow()
        with self._connect() as db:
            db.execute("""
                INSERT INTO editor_drafts
                (id,path,base_sha,base_content,proposed_content,status,created_at)
                VALUES(?,?,?,?,?,?,?)
            """, (draft_id, relative_path, current_sha, base_content, content, "PENDING", now))
        return {
            "id": draft_id, "path": relative_path, "base_sha": current_sha,
            "proposed_sha": _digest(content.encode("utf-8")),
            "status": "PENDING", "created_at": now,
        }

    def list_drafts(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as db:
            rows = db.execute("""
                SELECT id,path,base_sha,status,created_at,applied_at,applied_sha
                FROM editor_drafts ORDER BY created_at DESC LIMIT ?
            """, (max(1, min(int(limit), 200)),)).fetchall()
        return [dict(row) for row in rows]

    def get_draft(self, draft_id: str) -> dict[str, Any]:
        if not DRAFT_ID_RE.fullmatch(draft_id or ""):
            raise EditorError("DRAFT_ID_INVALID")
        with self._connect() as db:
            row = db.execute("SELECT * FROM editor_drafts WHERE id=?", (draft_id,)).fetchone()
        if row is None:
            raise EditorError("DRAFT_NOT_FOUND")
        return dict(row)

    def apply_draft(self, draft_id: str) -> dict[str, Any]:
        draft = self.get_draft(draft_id)
        if draft["status"] != "PENDING":
            raise EditorError("DRAFT_NOT_PENDING")
        path = self._path(draft["path"])
        path.parent.mkdir(parents=True, exist_ok=True)
        # Revalidate after directory creation and immediately before the write.
        path = self._path(draft["path"])
        if path.exists():
            if not path.is_file():
                raise EditorError("TARGET_NOT_A_FILE")
            current_sha = _digest(path.read_bytes())
        else:
            current_sha = ""
        if current_sha != draft["base_sha"]:
            raise EditorError("FILE_CHANGED_SINCE_DRAFT")
        encoded = draft["proposed_content"].encode("utf-8")
        if len(encoded) > MAX_FILE_BYTES:
            raise EditorError("DRAFT_CONTENT_TOO_LARGE")
        temporary_name = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb", prefix=".vaixlns-draft-", suffix=".tmp",
                dir=path.parent, delete=False
            ) as handle:
                temporary_name = handle.name
                handle.write(encoded)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary_name, path)
        except OSError:
            if temporary_name:
                try:
                    os.unlink(temporary_name)
                except OSError:
                    pass
            raise EditorError("DRAFT_APPLY_FAILED") from None
        applied_sha = _digest(encoded)
        now = _utcnow()
        with self._connect() as db:
            db.execute("""
                UPDATE editor_drafts SET status='APPLIED',applied_at=?,applied_sha=?
                WHERE id=? AND status='PENDING'
            """, (now, applied_sha, draft_id))
        return {
            "id": draft_id, "path": draft["path"], "status": "APPLIED",
            "applied_sha": applied_sha, "applied_at": now,
            "previous_sha": draft["base_sha"],
            "previous_content_preserved_in_draft_record": True,
        }
