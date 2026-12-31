from __future__ import annotations

import json
import os
import subprocess
import time
import uuid
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
COMPOSE_DIR = ROOT / "infra" / "open_webui"
GATEWAY = f"http://127.0.0.1:{os.getenv('VX_GATEWAY_PORT', '8001')}"
WEBUI = f"http://127.0.0.1:{os.getenv('OPEN_WEBUI_PORT', '3000')}"
MODEL = os.environ["VX_OLLAMA_MODEL"]
GATEWAY_KEY = os.environ["VX_GATEWAY_API_KEY"]
ADMIN_EMAIL = os.environ["WEBUI_ADMIN_EMAIL"]
ADMIN_PASSWORD = os.environ["WEBUI_ADMIN_PASSWORD"]

def status(name: str, detail: str = "") -> None:
    print(f"[PASS] {name}" + (f" — {detail}" if detail else ""), flush=True)

def compose(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        ["docker", "compose", "--env-file", ".env", "-f", "docker-compose.yml", *args],
        cwd=COMPOSE_DIR, text=True, capture_output=True
    )
    if result.stdout:
        print(result.stdout.rstrip(), flush=True)
    if check and result.returncode:
        raise RuntimeError(f"docker compose {' '.join(args)} failed: {result.stderr[-2000:]}")
    return result

def gateway_ledger() -> dict:
    code = (
        "import json; from infra.durable_store import DurableEventStore; "
        "s=DurableEventStore('/data/vx-gateway.sqlite3'); "
        "e=s.events(); print(json.dumps({'integrity':s.verify_integrity(),'count':len(e),"
        "'tool_results':sum(1 for x in e if x.event_type=='VX_GATEWAY_TOOL_RESULT'),"
        "'mcp_results':sum(1 for x in e if x.event_type=='VX_GATEWAY_MCP_RESULT')})); s.close()"
    )
    result = compose("exec", "-T", "vx-gateway", "python", "-c", code)
    return json.loads(result.stdout.strip().splitlines()[-1])

def wait_gateway(client: httpx.Client) -> None:
    for _ in range(60):
        try:
            response = client.get(GATEWAY + "/health")
            if response.status_code == 200 and response.json().get("ledger_integrity"):
                return
        except Exception:
            pass
        time.sleep(2)
    raise RuntimeError("VX Gateway health/ledger readiness timed out")

def main() -> None:
    headers = {"Authorization": f"Bearer {GATEWAY_KEY}"}
    with httpx.Client(timeout=240) as client:
        wait_gateway(client)
        status("Gateway health and ledger integrity")

        models = client.get(GATEWAY + "/v1/models", headers=headers)
        models.raise_for_status()
        if MODEL not in [item["id"] for item in models.json().get("data", [])]:
            raise RuntimeError("Admitted Ollama model is missing from /v1/models")
        status("Authenticated OpenAI model discovery", MODEL)

        init = client.post(GATEWAY + "/mcp", headers=headers, json={
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2025-03-26", "capabilities": {},
                       "clientInfo": {"name": "vx-live-acceptance", "version": "1.0"}}
        })
        init.raise_for_status()
        tools = client.post(GATEWAY + "/mcp", headers=headers, json={
            "jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}
        })
        tools.raise_for_status()
        if "github.read_file" not in [item["name"] for item in tools.json()["result"]["tools"]]:
            raise RuntimeError("MCP registry does not contain the single approved tool")
        status("MCP initialize and single-tool registry", "github.read_file")

        execution_id = str(uuid.uuid4())
        read = client.post(GATEWAY + "/mcp", headers=headers, json={
            "jsonrpc": "2.0", "id": 3, "method": "tools/call",
            "params": {"name": "github.read_file", "arguments": {"path": "README.md"},
                       "execution_id": execution_id}
        })
        read.raise_for_status()
        if read.json()["result"].get("isError") or not read.json()["result"].get("content"):
            raise RuntimeError("Live GitHub read-only MCP call failed: " + json.dumps(read.json().get("result", {}), ensure_ascii=False)[:500])
        status("Live GitHub MCP read", "README.md")

        unknown = client.post(GATEWAY + "/mcp", headers=headers, json={
            "jsonrpc": "2.0", "id": 4, "method": "tools/call",
            "params": {"name": "github.delete_repository", "arguments": {"path": "README.md"}}
        })
        unknown.raise_for_status()
        if not unknown.json()["result"].get("isError"):
            raise RuntimeError("Unknown MCP tool was not denied")
        status("Unknown MCP tool default-deny")

        chunks: list[str] = []
        with client.stream("POST", GATEWAY + "/v1/chat/completions", headers=headers, json={
            "model": MODEL,
            "messages": [{"role": "user", "content": "Reply with exactly VX_GATEWAY_STREAM_OK"}],
            "temperature": 0,
            "stream": True
        }) as response:
            response.raise_for_status()
            for line in response.iter_lines():
                if line.startswith("data: ") and line != "data: [DONE]":
                    try:
                        event = json.loads(line[6:])
                        chunks.append(event.get("choices", [{}])[0].get("delta", {}).get("content", ""))
                    except (ValueError, IndexError, KeyError):
                        pass
        if "VX_GATEWAY_STREAM_OK" not in "".join(chunks):
            raise RuntimeError("No live upstream token stream was observed")
        status("Live Ollama upstream SSE streaming")

        # Confirm that the Open WebUI container can reach the private gateway service.
        code = (
            "import os,urllib.request; "
            "r=urllib.request.Request('http://vx-gateway:8000/v1/models',"
            "headers={'Authorization':'Bearer '+os.environ['OPENAI_API_KEY']}); "
            "print(urllib.request.urlopen(r,timeout=15).read().decode())"
        )
        reachable = compose("exec", "-T", "open-webui", "python", "-c", code)
        if MODEL not in reachable.stdout:
            raise RuntimeError("Open WebUI container cannot reach VX Gateway")
        status("Open WebUI container → VX Gateway network route")

        # Authenticate to Open WebUI using its one-time local admin bootstrap account.
        ui_ready = False
        for _ in range(60):
            try:
                response = client.get(WEBUI + "/")
                if response.status_code < 400:
                    ui_ready = True
                    break
            except Exception:
                pass
            time.sleep(2)
        if not ui_ready:
            raise RuntimeError("Open WebUI did not become ready")
        signin = client.post(WEBUI + "/api/v1/auths/signin",
                             json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
        signin.raise_for_status()
        token = signin.json().get("token")
        if not token:
            raise RuntimeError("Open WebUI did not issue a bearer session token")
        ui_headers = {"Authorization": "Bearer " + token}
        ui_models = client.get(WEBUI + "/api/models", headers=ui_headers)
        ui_models.raise_for_status()
        if MODEL not in [item["id"] for item in ui_models.json().get("data", [])]:
            raise RuntimeError("Open WebUI does not discover the admitted model through VX")
        status("Authenticated Open WebUI model discovery")

        ui_chat = client.post(WEBUI + "/api/chat/completions", headers=ui_headers, json={
            "model": MODEL,
            "messages": [{"role": "user", "content": "Reply with exactly VX_OPEN_WEBUI_TO_GATEWAY_OK"}],
            "temperature": 0,
            "stream": False
        })
        ui_chat.raise_for_status()
        if not ui_chat.json().get("choices", [{}])[0].get("message", {}).get("content"):
            raise RuntimeError("Open WebUI → VX Gateway → Ollama did not return content")
        status("Live Open WebUI → VX Gateway → Ollama completion")

        before_tool = gateway_ledger()["tool_results"]
        ui_tool = client.post(WEBUI + "/api/chat/completions", headers=ui_headers, json={
            "model": MODEL,
            "messages": [{"role": "user", "content":
                "Call the github_read_file function exactly once with path README.md. "
                "Wait for the function result, then summarize the README in one sentence."}],
            "temperature": 0,
            "stream": False
        })
        ui_tool.raise_for_status()
        after_tool = gateway_ledger()
        if after_tool["tool_results"] <= before_tool or after_tool["mcp_results"] < 2:
            raise RuntimeError("Open WebUI model call did not traverse the governed MCP tool and ledger")
        status("Open WebUI model → MCP JSON-RPC → GitHub read → evidence ledger",
               f"tool_results {before_tool} → {after_tool['tool_results']}")

        before = gateway_ledger()
        if not before["integrity"]:
            raise RuntimeError("Ledger integrity failed before restart")
        compose("restart", "vx-gateway")
        wait_gateway(client)
        after = gateway_ledger()
        if not after["integrity"] or after["count"] < before["count"]:
            raise RuntimeError("Ledger failed persistence/restart verification")
        status("Ledger integrity and persistence after Gateway restart",
               f"{before['count']} → {after['count']} events")

        tamper_code = (
            "import tempfile; from infra.durable_store import DurableEventStore; "
            "p=tempfile.mktemp(suffix='.sqlite3'); s=DurableEventStore(p); "
            "s.append(event_id='tamper',event_type='TEST',aggregate_id='t',actor_id='ci',payload={'v':1}); "
            "s._conn.execute('UPDATE events SET payload_json=char(123)||char(125) WHERE event_id=?',('tamper',)); "
            "s._conn.commit(); print('TAMPER_DETECTED='+str(not s.verify_integrity()).lower()); s.close()"
        )
        tamper = compose("exec", "-T", "vx-gateway", "python", "-c", tamper_code)
        if "TAMPER_DETECTED=true" not in tamper.stdout:
            raise RuntimeError("Ledger hash-chain tampering was not detected")
        status("Hash-chain tamper detection")

        compose("stop", "ollama")
        outage = client.post(GATEWAY + "/v1/chat/completions", headers=headers, json={
            "model": MODEL, "messages": [{"role": "user", "content": "outage test"}]
        })
        if outage.status_code not in (502, 503, 504):
            raise RuntimeError(f"Expected clear Ollama outage failure, got {outage.status_code}")
        status("Ollama stopped → explicit Gateway failure", str(outage.status_code))

        compose("start", "ollama")
        time.sleep(25)
        recovered = False
        for _ in range(20):
            try:
                response = client.post(GATEWAY + "/v1/chat/completions", headers=headers, json={
                    "model": MODEL, "messages": [{"role": "user", "content": "Reply VX_RECOVERED"}],
                    "temperature": 0
                })
                if response.status_code == 200 and response.json().get("choices"):
                    recovered = True
                    break
            except Exception:
                pass
            time.sleep(3)
        if not recovered:
            raise RuntimeError("Gateway did not recover after Ollama restart")
        status("Ollama recovery after restart")

if __name__ == "__main__":
    main()
