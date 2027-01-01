"""Protocol-only smoke test for the pinned Yamori MCP server.

This sends initialize and tools/list only. It never calls a model tool, reads
agent sessions, or executes source files from the workspace.
"""
from __future__ import annotations

import json
import selectors
import shutil
import subprocess
import sys
import time
from pathlib import Path


EXPECTED_READ_TOOLS = {
    "explain_file",
    "find",
    "list_stages",
    "get_stage",
    "what_changed",
    "past_sessions",
}


def read_response(process: subprocess.Popen[str], request_id: int, timeout: float = 60.0) -> dict:
    if process.stdout is None:
        raise RuntimeError("MCP_STDOUT_UNAVAILABLE")

    selector = selectors.DefaultSelector()
    selector.register(process.stdout, selectors.EVENT_READ)
    deadline = time.monotonic() + timeout
    try:
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f"MCP_PROCESS_EXITED_{process.returncode}")
            events = selector.select(timeout=min(1.0, max(0.0, deadline - time.monotonic())))
            for key, _ in events:
                line = key.fileobj.readline()
                if not line:
                    continue
                try:
                    message = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(message, dict) and message.get("id") == request_id:
                    return message
    finally:
        selector.close()
    raise TimeoutError(f"MCP_RESPONSE_TIMEOUT_{request_id}")


def main() -> int:
    npx = shutil.which("npx")
    if not npx:
        print("npx is required; install Node.js 22.13.0 or later.", file=sys.stderr)
        return 2

    root = Path.cwd().resolve()
    command = [
        npx,
        "--yes",
        "--package=yamori@0.6.0",
        "yamori",
        "mcp",
        "--root",
        str(root),
    ]
    environment = dict(__import__("os").environ)
    environment["CI"] = "true"
    environment["YAMORI_NO_UPDATE_CHECK"] = "1"

    process = subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
        bufsize=1,
        env=environment,
    )
    try:
        if process.stdin is None:
            raise RuntimeError("MCP_STDIN_UNAVAILABLE")

        initialize = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "vaixlns-yamori-smoke", "version": "1.0.0"},
            },
        }
        process.stdin.write(json.dumps(initialize) + "\n")
        process.stdin.flush()
        initialized = read_response(process, 1)
        if "error" in initialized or not isinstance(initialized.get("result"), dict):
            raise RuntimeError("MCP_INITIALIZE_FAILED")

        process.stdin.write(
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}})
            + "\n"
        )
        process.stdin.write(
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
            + "\n"
        )
        process.stdin.flush()

        listing = read_response(process, 2)
        if "error" in listing:
            raise RuntimeError("MCP_TOOLS_LIST_FAILED")
        tools = listing.get("result", {}).get("tools", [])
        names = {
            item.get("name")
            for item in tools
            if isinstance(item, dict) and isinstance(item.get("name"), str)
        }
        missing = EXPECTED_READ_TOOLS - names
        if missing:
            raise RuntimeError("MCP_READ_TOOLS_MISSING:" + ",".join(sorted(missing)))

        print(
            "PASS: Yamori MCP initialize + tools/list; "
            "read-only tools present; no model or project tools invoked."
        )
        return 0
    finally:
        if process.stdin is not None:
            process.stdin.close()
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


if __name__ == "__main__":
    raise SystemExit(main())
