"""Fetch pinned Agency Agents Markdown into quarantine after Git-blob SHA verification.

No downloaded definition is parsed as executable code, imported, installed, or run.
Network access is opt-in via --fetch. Output is review material only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY = ROOT / "config" / "agency_agents.registry.v1.json"
DEFAULT_QUARANTINE = ROOT / "staging" / "agency-agents"
USER_AGENT = "VAIXLNS-pinned-reference-importer/1.0"
MAX_FILE_BYTES = 2_000_000


class ImportBlocked(ValueError):
    pass


def git_blob_sha(data: bytes) -> str:
    header = b"blob " + str(len(data)).encode("ascii") + b"\0"
    return hashlib.sha1(header + data).hexdigest()


def safe_relative_path(value: str) -> Path:
    path = PurePosixPath(value)
    if path.is_absolute() or not path.parts or any(part in ("", ".", "..") for part in path.parts):
        raise ImportBlocked("UNSAFE_SOURCE_PATH")
    if path.suffix.lower() != ".md":
        raise ImportBlocked("SOURCE_NOT_MARKDOWN")
    return Path(*path.parts)


def load_registry(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    upstream = data["upstream"]
    if upstream["repository"] != "msitarzewski/agency-agents":
        raise ImportBlocked("UNEXPECTED_UPSTREAM")
    commit = upstream["commit"]
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ImportBlocked("INVALID_PINNED_COMMIT")
    if data.get("governance", {}).get("default_policy") != "DENY":
        raise ImportBlocked("DEFAULT_POLICY_NOT_DENY")
    return data


def fetch_one(agent: dict, commit: str, timeout: float) -> bytes:
    relative = safe_relative_path(agent["source_path"])
    url = (
        "https://raw.githubusercontent.com/msitarzewski/agency-agents/"
        + commit + "/" + relative.as_posix()
    )
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        if response.status != 200:
            raise ImportBlocked("UPSTREAM_HTTP_STATUS_NOT_200")
        data = response.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise ImportBlocked("SOURCE_FILE_TOO_LARGE")
    actual = git_blob_sha(data)
    if actual != agent["source_blob_sha"]:
        raise ImportBlocked("GIT_BLOB_SHA_MISMATCH:" + agent["id"])
    return data


def materialize(registry: dict, destination: Path, timeout: float = 20.0) -> dict:
    commit = registry["upstream"]["commit"]
    entries = registry["agents"]
    root = destination / commit
    root.mkdir(parents=True, exist_ok=True)
    manifest_entries = []
    for agent in entries:
        relative = safe_relative_path(agent["source_path"])
        data = fetch_one(agent, commit, timeout)
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        manifest_entries.append({
            "agent_id": agent["id"],
            "source_path": agent["source_path"],
            "expected_git_blob_sha": agent["source_blob_sha"],
            "verified_git_blob_sha": git_blob_sha(data),
            "bytes": len(data),
            "review_state": "QUARANTINED_UNREVIEWED",
            "execution_enabled": False,
        })
    manifest = {
        "schema_version": "1.0.0",
        "status": "QUARANTINED_UNREVIEWED",
        "upstream_repository": registry["upstream"]["repository"],
        "upstream_commit": commit,
        "agent_count": len(manifest_entries),
        "verified_count": len(manifest_entries),
        "execution_enabled": False,
        "installation_enabled": False,
        "entries": manifest_entries,
    }
    (root / "IMPORT_MANIFEST.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return {
        "status": manifest["status"],
        "agent_count": len(manifest_entries),
        "verified_count": len(manifest_entries),
        "destination": str(root),
        "execution_enabled": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--destination", type=Path, default=DEFAULT_QUARANTINE)
    parser.add_argument("--fetch", action="store_true", help="opt in to network fetch")
    parser.add_argument("--timeout", type=float, default=20.0)
    args = parser.parse_args()
    try:
        registry = load_registry(args.registry)
        if not args.fetch:
            print(json.dumps({
                "status": "DRY_RUN",
                "agent_count": len(registry["agents"]),
                "pinned_commit": registry["upstream"]["commit"],
                "network_requested": False,
                "execution_enabled": False,
                "hint": "Pass --fetch to download pinned Markdown into quarantine.",
            }, indent=2))
            return 0
        result = materialize(registry, args.destination, args.timeout)
    except (OSError, UnicodeError, json.JSONDecodeError, urllib.error.URLError, ImportBlocked, KeyError) as exc:
        print(json.dumps({"status": "BLOCKED", "reason": str(exc)}, ensure_ascii=False))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
