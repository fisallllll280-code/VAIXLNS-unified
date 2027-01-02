"""Command-line entry point for the read-only codebase scanner."""
from __future__ import annotations
import argparse
from pathlib import Path
import sys
from .scanner import CodebaseScanner

def main() -> int:
    parser = argparse.ArgumentParser(description="Build a deterministic Python codebase graph.")
    parser.add_argument("root", nargs="?", default=".", help="repository root to scan")
    parser.add_argument("--output", help="write JSON graph to this path; stdout if omitted")
    parser.add_argument("--max-files", type=int, default=20_000)
    parser.add_argument("--max-file-bytes", type=int, default=1_000_000)
    parser.add_argument("--exclude-tests", action="store_true")
    args = parser.parse_args()
    result = CodebaseScanner(
        max_files=args.max_files,
        max_file_bytes=args.max_file_bytes,
        include_tests=not args.exclude_tests,
    ).scan(args.root)
    payload = result.to_json() + "\n"
    if args.output:
        target = Path(args.output)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(payload, encoding="utf-8")
        print(f"graph={target} files={result.files_scanned} skipped={result.files_skipped} nodes={len(result.nodes)} edges={len(result.edges)} fingerprint={result.fingerprint}")
    else:
        sys.stdout.write(payload)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
