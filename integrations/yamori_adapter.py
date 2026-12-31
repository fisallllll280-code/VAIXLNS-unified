"""Bounded read-only adapter for Yamori evidence.

The adapter accepts only allowlisted read-only MCP tool results or bounded
project-local JSON files. It never launches Yamori, executes project code,
stores credentials, or promotes evidence to canonical VAIXLNS state.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from typing import Any


MAX_EVIDENCE_BYTES = 1_000_000
READ_ONLY_MCP_TOOLS = frozenset(
    {
        "explain_file",
        "find",
        "list_stages",
        "get_stage",
        "what_changed",
        "past_sessions",
    }
)


@dataclass(frozen=True)
class YamoriEvidence:
    source: str
    kind: str
    payload: dict[str, Any]
    content_sha256: str
    tool_name: str | None = None


class YamoriAdapter:
    """Parse bounded Yamori outputs as untrusted evidence."""

    def __init__(self, workspace_root: str | Path):
        self.root = Path(workspace_root).resolve()

    @staticmethod
    def _decode_object(raw: bytes) -> dict[str, Any]:
        if len(raw) > MAX_EVIDENCE_BYTES:
            raise ValueError("YAMORI_EVIDENCE_TOO_LARGE")
        try:
            value = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ValueError("YAMORI_EVIDENCE_INVALID_JSON") from None
        if not isinstance(value, dict):
            raise ValueError("YAMORI_EVIDENCE_MUST_BE_OBJECT")
        return value

    def _confined(self, relative_path: str) -> Path:
        candidate_path = Path(relative_path)
        if not relative_path or candidate_path.is_absolute() or ".." in candidate_path.parts:
            raise ValueError("YAMORI_PATH_MUST_BE_RELATIVE_AND_CONFINED")

        candidate = self.root / candidate_path
        current = self.root
        for part in candidate_path.parts:
            current = current / part
            if current.is_symlink():
                raise ValueError("YAMORI_SYMLINK_PATH_BLOCKED")

        try:
            path = candidate.resolve(strict=True)
        except OSError:
            raise FileNotFoundError(relative_path) from None
        if not path.is_relative_to(self.root):
            raise ValueError("YAMORI_PATH_OUTSIDE_WORKSPACE")
        if not path.is_file():
            raise FileNotFoundError(relative_path)
        return path

    def read_json(self, relative_path: str) -> YamoriEvidence:
        path = self._confined(relative_path)
        with path.open("rb") as handle:
            raw = handle.read(MAX_EVIDENCE_BYTES + 1)
        payload = self._decode_object(raw)
        return YamoriEvidence(
            source=path.relative_to(self.root).as_posix(),
            kind="json",
            payload=payload,
            content_sha256=hashlib.sha256(raw).hexdigest(),
        )

    def ingest_mcp_tool_result(self, tool_name: str, result: Any) -> YamoriEvidence:
        """Accept one standard MCP result from the explicitly read-only tool set."""
        if tool_name not in READ_ONLY_MCP_TOOLS:
            raise ValueError("YAMORI_MCP_TOOL_NOT_ALLOWLISTED")
        if not isinstance(result, dict):
            raise ValueError("YAMORI_MCP_RESULT_MUST_BE_OBJECT")
        if result.get("isError") is True:
            raise ValueError("YAMORI_MCP_TOOL_FAILED")

        structured = result.get("structuredContent")
        if isinstance(structured, dict):
            raw = json.dumps(
                structured, ensure_ascii=False, separators=(",", ":"), sort_keys=True
            ).encode("utf-8")
        else:
            content = result.get("content")
            text_blocks = [
                item.get("text")
                for item in content
                if isinstance(item, dict)
                and item.get("type") == "text"
                and isinstance(item.get("text"), str)
            ] if isinstance(content, list) else []
            if len(text_blocks) != 1:
                raise ValueError("YAMORI_MCP_SINGLE_JSON_TEXT_BLOCK_REQUIRED")
            raw = text_blocks[0].encode("utf-8")

        payload = self._decode_object(raw)
        return YamoriEvidence(
            source=f"mcp:{tool_name}",
            kind="mcp_tool_result",
            payload=payload,
            content_sha256=hashlib.sha256(raw).hexdigest(),
            tool_name=tool_name,
        )

    @staticmethod
    def to_provenance(evidence: YamoriEvidence) -> dict[str, Any]:
        """Return metadata only; the payload is not persisted by this adapter."""
        record = {
            "authority": "VAIXLNS",
            "origin": "yamori",
            "source": evidence.source,
            "kind": evidence.kind,
            "content_sha256": evidence.content_sha256,
            "trust": "untrusted_external_evidence",
            "canonical": False,
            "execution_permitted": False,
        }
        if evidence.tool_name is not None:
            record["tool_name"] = evidence.tool_name
        return record
