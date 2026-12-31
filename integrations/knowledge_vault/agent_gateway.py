"""Capability-limited local agent gateway for knowledge-vault operations.

This is an adapter boundary, not a network server or Hermes account connector.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any

from .engine import AccessDenied, KnowledgeVault, VaultError, compile_skill_draft


@dataclass(frozen=True)
class AgentCapabilities:
    read_paths: tuple[str, ...] = ("notes", "sources")
    write_paths: tuple[str, ...] = ("notes", "skills/drafts")


class KnowledgeVaultAgentGateway:
    """Expose only three allowlisted operations to an external agent runtime."""

    def __init__(self, vault: KnowledgeVault, capabilities: AgentCapabilities | None = None):
        self.vault = vault
        self.capabilities = capabilities or AgentCapabilities()

    @staticmethod
    def _in_scope(path: str, grants: tuple[str, ...]) -> bool:
        if not isinstance(path, str) or not path.strip():
            return False
        candidate = PurePosixPath(path.replace("\\", "/"))
        if candidate.is_absolute() or any(part in ("", ".", "..") for part in candidate.parts):
            return False
        value = candidate.as_posix()
        return any(
            value == grant.rstrip("/") or value.startswith(grant.rstrip("/") + "/")
            for grant in grants
        )

    def dispatch(self, request: dict[str, Any]) -> dict[str, Any]:
        """Dispatch a strict local request; unknown operations fail closed."""
        if not isinstance(request, dict) or not isinstance(request.get("operation"), str):
            raise VaultError("INVALID_AGENT_REQUEST")
        operation = request["operation"]
        if operation == "read_note":
            if set(request) != {"operation", "path"}:
                raise VaultError("INVALID_AGENT_REQUEST")
            path = request["path"]
            if not self._in_scope(path, self.capabilities.read_paths):
                raise AccessDenied("AGENT_READ_SCOPE_DENIED")
            return {"status": "ok", "content": self.vault.read_note(path)}
        if operation == "write_note":
            if set(request) != {"operation", "path", "content"}:
                raise VaultError("INVALID_AGENT_REQUEST")
            path = request["path"]
            if not self._in_scope(path, self.capabilities.write_paths):
                raise AccessDenied("AGENT_WRITE_SCOPE_DENIED")
            event = self.vault.write_note(path, request["content"])
            return {"status": "ok", "event_sequence": event.sequence,
                    "event_hash": event.event_hash}
        if operation == "create_skill_draft":
            if set(request) != {"operation", "name", "purpose", "steps", "source_refs"}:
                raise VaultError("INVALID_AGENT_REQUEST")
            draft = compile_skill_draft(
                name=request["name"], purpose=request["purpose"],
                steps=request["steps"], source_refs=request["source_refs"],
            )
            slug = next(
                (line[4:] for line in draft.splitlines() if line.startswith("id: ")), ""
            )
            path = f"skills/drafts/{slug}.md"
            if not self._in_scope(path, self.capabilities.write_paths):
                raise AccessDenied("AGENT_SKILL_DRAFT_SCOPE_DENIED")
            event = self.vault.write_note(path, draft)
            return {"status": "draft_created", "path": path,
                    "execution": "disabled", "approval_required": True,
                    "event_sequence": event.sequence}
        raise AccessDenied("AGENT_OPERATION_NOT_ALLOWED")
