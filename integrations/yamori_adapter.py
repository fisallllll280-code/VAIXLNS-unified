"""Bounded read-only Yamori evidence adapter.

This adapter does not install Yamori, execute its code, store credentials,
or promote imported evidence to canonical VAIXLNS state.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class YamoriEvidence:
    source: str
    kind: str
    payload: dict[str, Any]
    content_sha256: str


class YamoriAdapter:
    """Parse bounded Yamori outputs as untrusted evidence."""

    def __init__(self, workspace_root: str | Path):
        self.root = Path(workspace_root).resolve()

    def _confined(self, relative_path: str) -> Path:
        path = (self.root / relative_path).resolve()
        if not path.is_relative_to(self.root):
            raise ValueError("YAMORI_PATH_OUTSIDE_WORKSPACE")
        if not path.is_file():
            raise FileNotFoundError(relative_path)
        return path

    def read_json(self, relative_path: str) -> YamoriEvidence:
        path = self._confined(relative_path)
        raw = path.read_bytes()
        if len(raw) > 1_000_000:
            raise ValueError("YAMORI_EVIDENCE_TOO_LARGE")
        digest = hashlib.sha256(raw).hexdigest()
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("YAMORI_EVIDENCE_MUST_BE_OBJECT")
        return YamoriEvidence(
            source=path.relative_to(self.root).as_posix(),
            kind="json",
            payload=data,
            content_sha256=digest,
        )

    @staticmethod
    def to_provenance(evidence: YamoriEvidence) -> dict[str, Any]:
        return {
            "authority": "VAIXLNS",
            "origin": "yamori",
            "source": evidence.source,
            "kind": evidence.kind,
            "content_sha256": evidence.content_sha256,
            "trust": "untrusted_external_evidence",
            "canonical": False,
            "execution_permitted": False,
        }
