"""Unified discovery catalog for repository, provider and local tools.

Catalog entries are never promoted to runnable or admitted by discovery alone.
Execution is delegated to the existing fail-closed execution gateway.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import argparse
import json
from pathlib import Path
import re
import sys
from typing import Iterable, Mapping
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.execution_fabric import Principal, build_default_gateway


@dataclass(frozen=True)
class LibraryTool:
    id: str
    name: str
    category: str
    source: str
    source_kind: str
    lifecycle_state: str
    runnable: bool
    access_mode: str
    approval_required: bool
    description: str
    url: str = ""
    visibility: str = ""
    evidence_status: str = "NOT_VERIFIED"

    def to_dict(self) -> dict:
        return asdict(self)


def _slug(value: str) -> str:
    value = re.sub(r"[^a-zA-Z0-9]+", "-", value).strip("-").lower()
    return value or "unnamed"


def _read_manifest(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("TOOL_LIBRARY_MANIFEST_UNAVAILABLE:" + path.name) from exc
    if not isinstance(value, dict):
        raise ValueError("TOOL_LIBRARY_MANIFEST_INVALID:" + path.name)
    return value


def _category(name: str) -> str:
    lowered = name.casefold()
    if any(token in lowered for token in ("sdk", "api", "provider", "adapter", "mcp")):
        return "integration"
    if any(token in lowered for token in ("whisper", "video", "media", "audio", "image")):
        return "media"
    if any(token in lowered for token in ("dataset", "data", "research")):
        return "data"
    if any(token in lowered for token in ("desktop", "react", "website", "engine", "web")):
        return "application"
    if any(token in lowered for token in ("pylance", "starter", "code", "source", "main")):
        return "developer"
    if any(token in lowered for token in ("naming", "vaixlns", "vx", "vlns", "csd")):
        return "vaixlns"
    return "repository"


class ToolLibrary:
    def __init__(self, root: str | Path = ROOT):
        self.root = Path(root).resolve()
        self._tools = self._load_tools()

    def _load_tools(self) -> dict[str, LibraryTool]:
        tools: dict[str, LibraryTool] = {}

        local_specs = (
            ("repo.search", "Local Repository Search", "developer", "read_only",
             "Search bounded local text/source files."),
            ("repo.read", "Local Repository Read", "developer", "read_only",
             "Read an allowlisted local file within a bounded line range."),
            ("repo.sha256", "Local Repository SHA-256", "developer", "read_only",
             "Compute a SHA-256 digest for an allowlisted local file."),
            ("json.inspect", "JSON Inspector", "developer", "read_only",
             "Validate JSON shape and return a content digest."),
        )
        for tool_id, name, category, access_mode, description in local_specs:
            tool = LibraryTool(
                id=tool_id, name=name, category=category, source="VAIXLNS Unified",
                source_kind="local_execution", lifecycle_state="ADMITTED_LOCAL",
                runnable=True, access_mode=access_mode, approval_required=False,
                description=description, evidence_status="LOCAL_EXECUTION_TESTED",
            )
            tools[tool.id] = tool

        inventory_path = self.root / "inventory" / "github-repositories.json"
        inventory = _read_manifest(inventory_path)
        for repo in inventory.get("repositories", []):
            if not isinstance(repo, dict):
                continue
            full_name = str(repo.get("full_name") or repo.get("name") or "").strip()
            name = str(repo.get("name") or full_name).strip()
            if not full_name or not name:
                continue
            tool_id = "repository." + _slug(full_name)
            tools[tool_id] = LibraryTool(
                id=tool_id,
                name=name,
                category=_category(name),
                source=full_name,
                source_kind="github_repository",
                lifecycle_state="DISCOVERED",
                runnable=False,
                access_mode="unknown",
                approval_required=True,
                description="Discovered repository provider; adapters and runtime evidence are not established.",
                url=str(repo.get("url") or ""),
                visibility=str(repo.get("visibility") or "unknown"),
                evidence_status="DISCOVERY_ONLY",
            )

        providers_path = self.root / "config" / "integrations.registry.json"
        provider_registry = _read_manifest(providers_path)
        for provider in provider_registry.get("providers", []):
            if not isinstance(provider, dict):
                continue
            provider_id = str(provider.get("provider_id") or "").strip()
            if not provider_id:
                continue
            name = str(provider.get("display_name") or provider_id)
            for capability in provider.get("capabilities", []) or []:
                if not isinstance(capability, dict):
                    continue
                capability_id = str(capability.get("capability_id") or "").strip()
                if not capability_id:
                    continue
                tool_id = "capability." + _slug(capability_id)
                access_mode = str(capability.get("access_mode") or "unknown")
                tools[tool_id] = LibraryTool(
                    id=tool_id,
                    name=capability_id,
                    category=str(provider.get("category") or "integration"),
                    source=name,
                    source_kind="provider_capability",
                    lifecycle_state="DISCOVERED",
                    runnable=False,
                    access_mode=access_mode,
                    approval_required=bool(capability.get("approval_required", True)),
                    description=str(capability.get("description") or "Discovered provider capability."),
                    evidence_status="DISCOVERY_ONLY",
                )

        platform_path = self.root / "config" / "platform-capabilities.registry.json"
        platform_registry = _read_manifest(platform_path)
        for suite in platform_registry.get("capability_suites", []):
            if not isinstance(suite, dict):
                continue
            suite_id = str(suite.get("suite_id") or "platform")
            for capability in suite.get("capabilities", []):
                if not isinstance(capability, dict):
                    continue
                capability_id = str(capability.get("id") or "").strip()
                if not capability_id:
                    continue
                tool_id = "platform." + _slug(suite_id) + "." + _slug(capability_id)
                tools[tool_id] = LibraryTool(
                    id=tool_id,
                    name=capability_id,
                    category="platform",
                    source=str(suite.get("source_product") or suite_id),
                    source_kind="platform_capability",
                    lifecycle_state="DISCOVERED",
                    runnable=False,
                    access_mode=str(capability.get("mode") or "unknown"),
                    approval_required=bool(capability.get("approval_required", True)),
                    description=str(capability.get("description") or suite.get("purpose") or "Discovered platform capability."),
                    evidence_status="DISCOVERY_ONLY",
                )
        return tools

    def list(self, query: str = "", category: str = "", lifecycle: str = "",
             limit: int = 1000) -> dict:
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 5000:
            raise ValueError("INVALID_LIMIT")
        query_folded = query.strip().casefold()
        category_folded = category.strip().casefold()
        lifecycle_folded = lifecycle.strip().casefold()
        rows = []
        for tool in self._tools.values():
            haystack = " ".join((tool.id, tool.name, tool.category, tool.source, tool.description)).casefold()
            if query_folded and query_folded not in haystack:
                continue
            if category_folded and tool.category.casefold() != category_folded:
                continue
            if lifecycle_folded and tool.lifecycle_state.casefold() != lifecycle_folded:
                continue
            rows.append(tool.to_dict())
        rows.sort(key=lambda row: (row["id"]))
        summary = {
            "total": len(rows),
            "admitted_local": sum(row["lifecycle_state"] == "ADMITTED_LOCAL" for row in rows),
            "discovered": sum(row["lifecycle_state"] == "DISCOVERED" for row in rows),
            "runnable": sum(bool(row["runnable"]) for row in rows),
        }
        return {"summary": summary, "tools": rows[:limit]}

    def get(self, tool_id: str) -> LibraryTool | None:
        return self._tools.get(tool_id)

    def execute(self, tool_id: str, args: Mapping, request_id: str = "") -> dict:
        tool = self.get(tool_id)
        if tool is None:
            raise KeyError("TOOL_NOT_FOUND")
        if tool.source_kind != "local_execution" or not tool.runnable:
            raise PermissionError("TOOL_NOT_LOCAL_ADMITTED")
        gateway = build_default_gateway(self.root)
        principal = Principal(
            "tool-library-api",
            frozenset({
                "read:search", "read:public-repositories", "read:source-corpus",
                "read:engineering-contract", "read:provenance",
            }),
        )
        result = gateway.call(principal, tool_id, args, request_id=request_id or str(uuid4()))
        return {
            "tool": tool.to_dict(),
            "request_id": result.request_id,
            "status": result.status,
            "reason_code": result.reason_code,
            "output": result.output,
            "event_hash": result.event_hash,
        }


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="VAIXLNS unified tool library")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    execute = sub.add_parser("execute")
    execute.add_argument("tool_id")
    execute.add_argument("--args-json", default="{}")
    args = parser.parse_args(list(argv) if argv is not None else None)
    library = ToolLibrary()
    if args.command == "list":
        print(json.dumps(library.list(), ensure_ascii=False, indent=2))
        return 0
    try:
        call_args = json.loads(args.args_json)
    except json.JSONDecodeError:
        parser.error("--args-json must be valid JSON")
    if not isinstance(call_args, dict):
        parser.error("--args-json must decode to an object")
    try:
        result = library.execute(args.tool_id, call_args)
    except (KeyError, PermissionError) as exc:
        print(json.dumps({"status": "BLOCKED", "reason_code": str(exc).strip("'")},
                         ensure_ascii=False, indent=2))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "SUCCESS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
