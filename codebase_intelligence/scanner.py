"""Deterministic, read-only Python codebase scanner.

Uses the standard-library AST. It never imports or executes target modules.
"""
from __future__ import annotations
import ast
import hashlib
import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable

DEFAULT_EXCLUDED_DIRS = {
    ".git", ".hg", ".svn", ".venv", "venv", "env", "__pycache__",
    "node_modules", "dist", "build", ".tox", ".mypy_cache", ".pytest_cache",
    ".next", ".cache", "vendor",
}
DEFAULT_EXCLUDED_NAMES = {
    ".env", ".env.local", ".env.production", "id_rsa", "id_ed25519",
    "credentials.json", "secrets.json",
}
DEFAULT_MAX_FILE_BYTES = 1_000_000

@dataclass(frozen=True)
class GraphNode:
    id: str
    kind: str
    path: str
    name: str
    qualified_name: str = ""
    line: int = 1
    metadata: dict[str, Any] = field(default_factory=dict)

@dataclass(frozen=True)
class GraphEdge:
    source: str
    target: str
    relation: str

@dataclass
class ScanResult:
    schema_version: str
    root_label: str
    files_scanned: int
    files_skipped: int
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    diagnostics: list[dict[str, str]]
    fingerprint: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "root_label": self.root_label,
            "files_scanned": self.files_scanned,
            "files_skipped": self.files_skipped,
            "nodes": [asdict(n) for n in self.nodes],
            "edges": [asdict(e) for e in self.edges],
            "diagnostics": list(self.diagnostics),
            "fingerprint": self.fingerprint,
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False, indent=2)

class _PythonExtractor(ast.NodeVisitor):
    def __init__(self, relative_path: str) -> None:
        self.path = relative_path
        self.nodes: list[GraphNode] = []
        self.edges: list[GraphEdge] = []
        self.module_id = self._id("module", relative_path)
        self.nodes.append(GraphNode(self.module_id, "module", relative_path, Path(relative_path).stem))
        self._scope: list[str] = []

    @staticmethod
    def _id(kind: str, value: str) -> str:
        digest = hashlib.sha256(f"{kind}:{value}".encode("utf-8")).hexdigest()[:20]
        return f"{kind}:{digest}"

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            self._add_import(alias.name, node.lineno)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        self._add_import("." * node.level + (node.module or ""), node.lineno)

    def _add_import(self, name: str, line: int) -> None:
        node_id = self._id("import", f"{self.path}:{line}:{name}")
        self.nodes.append(GraphNode(node_id, "import", self.path, name, line=line))
        self.edges.append(GraphEdge(self.module_id, node_id, "IMPORTS"))

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self._add_definition(node, "class")
        self._scope.append(node.name)
        self.generic_visit(node)
        self._scope.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._add_definition(node, "function")
        self._scope.append(node.name)
        self.generic_visit(node)
        self._scope.pop()

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._add_definition(node, "function")
        self._scope.append(node.name)
        self.generic_visit(node)
        self._scope.pop()

    def _add_definition(self, node: ast.AST, kind: str) -> None:
        name = getattr(node, "name", "<unknown>")
        qualified = ".".join([*self._scope, name])
        node_id = self._id(kind, f"{self.path}:{qualified}")
        metadata = {"async": isinstance(node, ast.AsyncFunctionDef)} if kind == "function" else {}
        self.nodes.append(GraphNode(
            node_id, kind, self.path, name, qualified,
            line=getattr(node, "lineno", 1), metadata=metadata,
        ))
        self.edges.append(GraphEdge(self.module_id, node_id, "DECLARES"))

class CodebaseScanner:
    """Scan Python files without executing or modifying the target tree."""

    def __init__(
        self, *, max_files: int = 20_000,
        max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
        excluded_dirs: Iterable[str] = DEFAULT_EXCLUDED_DIRS,
        include_tests: bool = True,
    ) -> None:
        if max_files < 1 or max_file_bytes < 1:
            raise ValueError("scan limits must be positive")
        self.max_files = max_files
        self.max_file_bytes = max_file_bytes
        self.excluded_dirs = set(excluded_dirs)
        self.include_tests = include_tests

    def scan(self, root: str | os.PathLike[str]) -> ScanResult:
        root_path = Path(root).resolve(strict=True)
        if not root_path.is_dir():
            raise ValueError("scan root must be a directory")
        candidates: list[Path] = []
        skipped = 0
        diagnostics: list[dict[str, str]] = []
        for current, dirs, names in os.walk(root_path, followlinks=False):
            dirs[:] = sorted(
                d for d in dirs
                if d not in self.excluded_dirs and not (Path(current) / d).is_symlink()
            )
            for name in sorted(names):
                path = Path(current) / name
                if path.is_symlink() or name in DEFAULT_EXCLUDED_NAMES:
                    skipped += 1
                    continue
                if path.suffix != ".py":
                    continue
                if not self.include_tests and (name.startswith("test_") or "tests" in path.parts):
                    skipped += 1
                    continue
                candidates.append(path)
                if len(candidates) > self.max_files:
                    raise ValueError(f"file limit exceeded: {self.max_files}")

        nodes: list[GraphNode] = []
        edges: list[GraphEdge] = []
        scanned = 0
        for path in candidates:
            relative = path.relative_to(root_path).as_posix()
            try:
                if path.stat().st_size > self.max_file_bytes:
                    skipped += 1
                    diagnostics.append({"path": relative, "kind": "size_limit"})
                    continue
                source = path.read_text(encoding="utf-8")
                tree = ast.parse(source, filename=relative)
                extractor = _PythonExtractor(relative)
                extractor.visit(tree)
                nodes.extend(extractor.nodes)
                edges.extend(extractor.edges)
                scanned += 1
            except (OSError, UnicodeError) as exc:
                skipped += 1
                diagnostics.append({"path": relative, "kind": type(exc).__name__})
            except SyntaxError as exc:
                skipped += 1
                diagnostics.append({"path": relative, "kind": "syntax_error", "detail": str(exc)})

        nodes.sort(key=lambda n: (n.path, n.line, n.kind, n.qualified_name, n.id))
        edges.sort(key=lambda e: (e.source, e.relation, e.target))
        payload = {
            "schema_version": "VXA-CI-001/0.1.0",
            "nodes": [asdict(n) for n in nodes],
            "edges": [asdict(e) for e in edges],
            "diagnostics": diagnostics,
        }
        fingerprint = hashlib.sha256(
            json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
        ).hexdigest()
        return ScanResult(
            schema_version="VXA-CI-001/0.1.0", root_label=root_path.name,
            files_scanned=scanned, files_skipped=skipped, nodes=nodes,
            edges=edges, diagnostics=diagnostics, fingerprint=fingerprint,
        )
