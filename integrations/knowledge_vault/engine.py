"""Local-first knowledge vault with scoped access and an append-only audit chain.

This module stores Markdown notes and skill *drafts*. It never executes skills,
runs shell commands, follows symlinks, or accesses paths outside the vault root.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import threading
from typing import Iterable


class VaultError(RuntimeError):
    """Base vault error with non-sensitive messages."""


class AccessDenied(VaultError):
    """Requested operation is outside the configured capability boundary."""


@dataclass(frozen=True)
class VaultConfig:
    root: Path
    read_paths: tuple[str, ...] = ("notes", "sources", "skills")
    write_paths: tuple[str, ...] = ("notes", "skills/drafts")
    max_file_bytes: int = 1_000_000


@dataclass(frozen=True)
class VaultEvent:
    sequence: int
    timestamp: str
    operation: str
    path: str
    content_sha256: str
    previous_hash: str
    event_hash: str


@dataclass(frozen=True)
class VaultIndex:
    notes: tuple[str, ...]
    links: dict[str, tuple[str, ...]]
    backlinks: dict[str, tuple[str, ...]]
    unresolved: dict[str, tuple[str, ...]]


class KnowledgeVault:
    """A capability-scoped Markdown vault; permissions are explicit allowlists."""

    _WIKILINK = re.compile(r"!?(?:\[\[)([^\]|#]+)(?:#[^\]|]+)?(?:\|[^\]]*)?\]\]")
    _MDLINK = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
    _ledger_lock = threading.RLock()

    def __init__(self, config: VaultConfig):
        self.config = config
        self.root = Path(config.root).expanduser().resolve()
        if config.max_file_bytes <= 0:
            raise ValueError("INVALID_MAX_FILE_BYTES")
        self.root.mkdir(parents=True, exist_ok=True)
        self._meta = self.root / ".vaixlns"
        if self._meta.is_symlink():
            raise AccessDenied("AUDIT_PATH_SYMLINK_REJECTED")
        self._meta.mkdir(exist_ok=True)
        self._ledger = self._meta / "events.jsonl"
        if self._ledger.is_symlink():
            raise AccessDenied("AUDIT_LEDGER_SYMLINK_REJECTED")

    @staticmethod
    def _normalise_relative(raw: str) -> PurePosixPath:
        if not isinstance(raw, str) or not raw.strip() or "\x00" in raw:
            raise AccessDenied("INVALID_VAULT_PATH")
        candidate = raw.replace("\\", "/")
        path = PurePosixPath(candidate)
        if path.is_absolute() or any(part in ("", ".", "..") for part in path.parts):
            raise AccessDenied("PATH_OUTSIDE_VAULT")
        if not path.parts or path.parts[0] == ".vaixlns":
            raise AccessDenied("RESERVED_VAULT_PATH")
        if path.suffix.lower() not in (".md", ".markdown"):
            raise AccessDenied("MARKDOWN_ONLY")
        return path

    def _allowed(self, rel: PurePosixPath, grants: Iterable[str]) -> bool:
        value = rel.as_posix()
        for grant in grants:
            prefix = PurePosixPath(grant).as_posix().rstrip("/")
            if value == prefix or value.startswith(prefix + "/"):
                return True
        return False

    def _resolve(self, rel: PurePosixPath) -> Path:
        target = self.root.joinpath(*rel.parts)
        # Reject symlinks in every existing path component, not only the leaf.
        cursor = self.root
        for part in rel.parts:
            cursor = cursor / part
            if cursor.is_symlink():
                raise AccessDenied("SYMLINK_PATH_REJECTED")
        resolved = target.resolve(strict=False)
        if resolved != self.root and self.root not in resolved.parents:
            raise AccessDenied("PATH_OUTSIDE_VAULT")
        return target

    def _append_event(self, operation: str, path: str, content: bytes) -> VaultEvent:
        if self._ledger.is_symlink():
            raise AccessDenied("AUDIT_LEDGER_SYMLINK_REJECTED")
        with self._ledger_lock:
            events = self.events()
            previous = events[-1].event_hash if events else "0" * 64
            record = {
                "sequence": len(events) + 1,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "operation": operation,
                "path": path,
                "content_sha256": hashlib.sha256(content).hexdigest(),
                "previous_hash": previous,
            }
            canonical = json.dumps(record, sort_keys=True, separators=(",", ":"))
            event_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
            record["event_hash"] = event_hash
            with self._ledger.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, sort_keys=True) + "\n")
                handle.flush()
                os.fsync(handle.fileno())
            return VaultEvent(**record)

    def events(self) -> tuple[VaultEvent, ...]:
        if self._ledger.is_symlink():
            raise AccessDenied("AUDIT_LEDGER_SYMLINK_REJECTED")
        if not self._ledger.exists():
            return ()
        result: list[VaultEvent] = []
        try:
            for line in self._ledger.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    result.append(VaultEvent(**json.loads(line)))
        except (OSError, ValueError, TypeError, KeyError):
            raise VaultError("AUDIT_LEDGER_UNREADABLE") from None
        return tuple(result)

    def verify_ledger(self) -> bool:
        previous = "0" * 64
        for expected_sequence, event in enumerate(self.events(), start=1):
            record = {
                "sequence": event.sequence,
                "timestamp": event.timestamp,
                "operation": event.operation,
                "path": event.path,
                "content_sha256": event.content_sha256,
                "previous_hash": event.previous_hash,
            }
            canonical = json.dumps(record, sort_keys=True, separators=(",", ":"))
            calculated = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
            if event.sequence != expected_sequence or event.previous_hash != previous:
                return False
            if calculated != event.event_hash:
                return False
            previous = event.event_hash
        return True

    def verify_current_notes(self) -> bool:
        """Verify each note matches its latest recorded write event."""
        latest: dict[str, str] = {}
        for event in self.events():
            if event.operation == "write":
                latest[event.path] = event.content_sha256
        for relative_path, expected_hash in latest.items():
            try:
                rel = self._normalise_relative(relative_path)
                target = self._resolve(rel)
                if not target.is_file() or target.stat().st_size > self.config.max_file_bytes:
                    return False
                actual_hash = hashlib.sha256(target.read_bytes()).hexdigest()
            except (OSError, VaultError):
                return False
            if actual_hash != expected_hash:
                return False
        return True

    def read_note(self, relative_path: str) -> str:
        rel = self._normalise_relative(relative_path)
        if not self._allowed(rel, self.config.read_paths):
            raise AccessDenied("READ_NOT_ALLOWED")
        target = self._resolve(rel)
        try:
            if not target.is_file() or target.stat().st_size > self.config.max_file_bytes:
                raise VaultError("NOTE_MISSING_OR_TOO_LARGE")
            return target.read_text(encoding="utf-8")
        except OSError:
            raise VaultError("NOTE_UNAVAILABLE") from None

    def write_note(self, relative_path: str, content: str) -> VaultEvent:
        rel = self._normalise_relative(relative_path)
        if not self._allowed(rel, self.config.write_paths):
            raise AccessDenied("WRITE_NOT_ALLOWED")
        if not isinstance(content, str):
            raise VaultError("INVALID_NOTE_CONTENT")
        payload = content.encode("utf-8")
        if len(payload) > self.config.max_file_bytes:
            raise VaultError("NOTE_TOO_LARGE")
        target = self._resolve(rel)
        target.parent.mkdir(parents=True, exist_ok=True)
        # Re-resolve after creating directories to catch a symlink race.
        target = self._resolve(rel)
        temporary = target.with_name(target.name + ".tmp")
        try:
            with temporary.open("x", encoding="utf-8") as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, target)
        except FileExistsError:
            raise VaultError("WRITE_CONFLICT") from None
        except OSError:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass
            raise VaultError("NOTE_WRITE_FAILED") from None
        return self._append_event("write", rel.as_posix(), payload)

    def list_notes(self, *, include_sources: bool = True, include_skills: bool = True) -> tuple[str, ...]:
        roots = ["notes"]
        if include_sources:
            roots.append("sources")
        if include_skills:
            roots.append("skills")
        found: list[str] = []
        for folder in roots:
            base = self.root / folder
            if not base.exists():
                continue
            for path in base.rglob("*.md"):
                rel = path.relative_to(self.root).as_posix()
                parsed = self._normalise_relative(rel)
                if self._allowed(parsed, self.config.read_paths):
                    self._resolve(parsed)
                    found.append(rel)
        return tuple(sorted(found))

    def build_index(self) -> VaultIndex:
        notes = self.list_notes()
        known = {Path(item).stem.casefold(): item for item in notes}
        links: dict[str, tuple[str, ...]] = {}
        backlinks_work: dict[str, list[str]] = {item: [] for item in notes}
        unresolved: dict[str, tuple[str, ...]] = {}
        for source in notes:
            body = self.read_note(source)
            raw_targets = self._WIKILINK.findall(body) + self._MDLINK.findall(body)
            resolved_targets: list[str] = []
            missing: list[str] = []
            for raw in raw_targets:
                clean = raw.strip().split("#", 1)[0]
                if clean.startswith(("https://", "http://", "mailto:")):
                    continue
                stem = Path(clean).stem.casefold()
                target = known.get(stem)
                if target:
                    resolved_targets.append(target)
                    backlinks_work[target].append(source)
                else:
                    missing.append(clean)
            links[source] = tuple(sorted(set(resolved_targets)))
            if missing:
                unresolved[source] = tuple(sorted(set(missing)))
        backlinks = {key: tuple(sorted(set(value))) for key, value in backlinks_work.items()}
        return VaultIndex(notes, links, backlinks, unresolved)


def compile_skill_draft(
    *, name: str, purpose: str, steps: Iterable[str], source_refs: Iterable[str] = ()
) -> str:
    """Compile a human-readable skill draft. This function never executes it."""
    if not isinstance(name, str) or not name.strip():
        raise VaultError("INVALID_SKILL_NAME")
    slug = re.sub(r"[^a-z0-9-]+", "-", name.strip().lower()).strip("-")
    if not slug or len(slug) > 80:
        raise VaultError("INVALID_SKILL_NAME")
    if isinstance(steps, (str, bytes)) or steps is None:
        raise VaultError("INVALID_SKILL_STEPS")
    try:
        clean_steps = [step.strip() for step in steps if isinstance(step, str) and step.strip()]
    except TypeError:
        raise VaultError("INVALID_SKILL_STEPS") from None
    if not clean_steps or len(clean_steps) > 50:
        raise VaultError("INVALID_SKILL_STEPS")
    safe_purpose = purpose.strip() if isinstance(purpose, str) else ""
    if not safe_purpose or len(safe_purpose) > 1000:
        raise VaultError("INVALID_SKILL_PURPOSE")
    refs = [ref.strip() for ref in source_refs if isinstance(ref, str) and ref.strip()]
    lines = [
        "---", f"id: {slug}", "status: draft", "execution: disabled",
        "approval_required: true", "source_refs:",
    ]
    lines.extend(f"  - {json.dumps(ref)}" for ref in refs)
    lines.extend(["---", "", f"# {name.strip()}", "", safe_purpose, "", "## Procedure", ""])
    lines.extend(f"{index}. {step}" for index, step in enumerate(clean_steps, start=1))
    lines.extend(["", "## Safety", "", "- Draft only; no automatic execution.",
                  "- Review permissions, inputs, side effects, and rollback before approval.", ""])
    return "\n".join(lines)
