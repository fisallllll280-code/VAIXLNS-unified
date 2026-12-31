from __future__ import annotations

import asyncio, base64, hashlib, hmac, json, os, re, secrets, time, urllib.error, urllib.parse, urllib.request, uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse
from infra.durable_store import DurableEventStore

OLLAMA_URL = os.getenv("VX_OLLAMA_URL", "http://ollama:11434").rstrip("/")
MODEL = os.getenv("VX_OLLAMA_MODEL", "").strip()
API_KEY = os.getenv("VX_GATEWAY_API_KEY", "")
LEDGER_PATH = os.getenv("VX_LEDGER_PATH", "/data/vx-gateway.sqlite3")
QUEUE_LIMIT = max(1, min(int(os.getenv("VX_QUEUE_LIMIT", "8")), 64))
TIMEOUT = max(1, min(int(os.getenv("VX_REQUEST_TIMEOUT_SECONDS", "90")), 300))
RETRIES = max(0, min(int(os.getenv("VX_RETRIES", "1")), 2))
GITHUB_OWNER = os.getenv("VX_GITHUB_OWNER", "fisallllll280-code")
GITHUB_REPO = os.getenv("VX_GITHUB_REPO", "VAIXLNS-unified")
GITHUB_ALLOWED = (GITHUB_OWNER, GITHUB_REPO)
GITHUB_TOOL = "github.read_file"
GITHUB_FUNCTION_NAME = "github_read_file"
POLICY_PATH = Path(os.getenv("VX_GATEWAY_POLICY_PATH", str(Path(__file__).resolve().parents[2] / "config" / "vx_gateway_policy.v1.json")))
POLICY = json.loads(POLICY_PATH.read_text(encoding="utf-8"))
TOOL_POLICY = next((x for x in POLICY.get("tools", []) if x.get("name") == GITHUB_TOOL), {})
MODEL_POLICY = next((x for x in POLICY.get("models", []) if x.get("provider") == "ollama"), {})
LIMITS = POLICY.get("limits", {})
QUEUE_LIMIT = max(1, min(QUEUE_LIMIT, int(LIMITS.get("queue_capacity", 8))))
TIMEOUT = max(1, min(TIMEOUT, int(LIMITS.get("request_timeout_seconds", 90))))
RETRIES = max(0, min(RETRIES, int(LIMITS.get("max_retries", 1))))
TOOL_TIMEOUT = max(1, int(LIMITS.get("tool_timeout_seconds", 15)))
CIRCUIT_FAILURE_THRESHOLD = max(1, int(LIMITS.get("circuit_breaker_failure_threshold", 3)))
CIRCUIT_COOLDOWN = max(1, int(LIMITS.get("circuit_breaker_cooldown_seconds", 20)))
MAX_TOOL_RESULT_BYTES = max(1024, int(TOOL_POLICY.get("max_result_bytes", 12000)))
MAX_CONCURRENCY = max(1, min(int(LIMITS.get("max_concurrency", 2)), QUEUE_LIMIT))

def ollama_options(request_body: dict[str, Any]) -> dict[str, Any]:
    options: dict[str, Any] = {}
    temperature = request_body.get("temperature")
    if isinstance(temperature, (int, float)) and not isinstance(temperature, bool):
        options["temperature"] = max(0.0, min(2.0, float(temperature)))
    top_p = request_body.get("top_p")
    if isinstance(top_p, (int, float)) and not isinstance(top_p, bool):
        options["top_p"] = max(0.01, min(1.0, float(top_p)))
    seed = request_body.get("seed")
    if isinstance(seed, int) and not isinstance(seed, bool):
        options["seed"] = seed
    stop = request_body.get("stop")
    if isinstance(stop, str):
        options["stop"] = [stop]
    elif isinstance(stop, list) and all(isinstance(x, str) for x in stop):
        options["stop"] = stop[:8]
    token_limit = request_body.get("max_completion_tokens", request_body.get("max_tokens"))
    if isinstance(token_limit, int) and not isinstance(token_limit, bool):
        options["num_predict"] = max(1, min(8192, token_limit))
    return options

def policy_allows_model(model: str) -> bool:
    env_name = MODEL_POLICY.get("id_source")
    return bool(POLICY.get("default_decision") == "DENY" and MODEL_POLICY.get("enabled") is True
                and env_name and os.getenv(env_name, MODEL) == model and model)

def policy_allows_tool(name: str) -> bool:
    item = next((x for x in POLICY.get("tools", []) if x.get("name") == name), None)
    return bool(POLICY.get("default_decision") == "DENY" and item and item.get("enabled") is True
                and item.get("operation") == "read" and item.get("repository") == f"{GITHUB_OWNER}/{GITHUB_REPO}")

TOOL_DEF = [{
    "type": "function",
    "function": {
        "name": GITHUB_FUNCTION_NAME,
        "description": "Read a bounded text file from the one allowlisted GitHub repository. Read-only.",
        "parameters": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
            "additionalProperties": False
        }
    }
}]
semaphore = asyncio.Semaphore(MAX_CONCURRENCY)
admission_queue: asyncio.Queue[str] = asyncio.Queue(maxsize=QUEUE_LIMIT)
ledger: DurableEventStore | None = None
failure_count = 0
circuit_open_until = 0.0

def digest(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str).encode()
    return hashlib.sha256(raw).hexdigest()

def record(execution_id: str, kind: str, status: str, payload: dict[str, Any]) -> None:
    assert ledger is not None
    safe = {k: v for k, v in payload.items() if not re.search(r"token|secret|password|authorization|prompt|content", k, re.I)}
    ledger.append(
        event_id=f"{execution_id}:{kind}:{uuid.uuid4().hex}",
        event_type=f"VX_GATEWAY_{kind.upper()}",
        aggregate_id=execution_id,
        actor_id="VX-Gateway",
        capability=kind,
        payload={"status": status, "metadata": safe, "payload_sha256": digest(payload)},
    )

def auth_ok(value: str | None) -> bool:
    if not API_KEY or not value or not value.startswith("Bearer "):
        return False
    candidate = value[7:].encode()
    return secrets.compare_digest(candidate, API_KEY.encode())

def scoped_grant(execution_id: str, capability: str, ttl: int | None = None) -> dict[str, Any]:
    # Only policy-admitted capabilities can receive a short-lived, execution-bound grant.
    if capability == "model:ollama":
        if not policy_allows_model(MODEL):
            raise PermissionError("MODEL_NOT_ADMITTED")
        ttl = min(ttl or 60, 60)
    elif capability == f"tool:{GITHUB_TOOL}":
        if not policy_allows_tool(GITHUB_TOOL):
            raise PermissionError("TOOL_NOT_ADMITTED")
        ttl = min(ttl or int(TOOL_POLICY.get("grant_ttl_seconds", 60)), 60)
    else:
        raise PermissionError("CAPABILITY_NOT_ADMITTED")
    grant = {"execution_id": execution_id, "capability": capability, "expires_at": int(time.time()) + ttl}
    grant["signature"] = hmac.new(API_KEY.encode(), digest(grant).encode(), hashlib.sha256).hexdigest()
    return grant

def grant_valid(grant: dict[str, Any], execution_id: str, capability: str) -> bool:
    if not isinstance(grant, dict) or not API_KEY:
        return False
    unsigned = {k: v for k, v in grant.items() if k != "signature"}
    expected = hmac.new(API_KEY.encode(), digest(unsigned).encode(), hashlib.sha256).hexdigest()
    signature = grant.get("signature", "")
    admitted = (policy_allows_model(MODEL) if capability == "model:ollama"
                else policy_allows_tool(GITHUB_TOOL) if capability == f"tool:{GITHUB_TOOL}" else False)
    try:
        expires_at = int(grant.get("expires_at", 0))
    except (TypeError, ValueError):
        return False
    return bool(admitted and secrets.compare_digest(str(signature), expected)
                and grant.get("execution_id") == execution_id
                and grant.get("capability") == capability
                and expires_at > int(time.time()))

def github_read(path: str) -> dict[str, Any]:
    if not policy_allows_tool(GITHUB_TOOL):
        raise PermissionError("TOOL_NOT_ADMITTED")
    if not isinstance(path, str) or not path or path.startswith("/") or ".." in Path(path).parts:
        raise ValueError("GITHUB_PATH_DENIED")
    if len(path) > 240 or not re.fullmatch(r"[A-Za-z0-9._/-]+", path):
        raise ValueError("GITHUB_PATH_INVALID")
    url = f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/contents/{urllib.parse.quote(path, safe='/')}"
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "VAIXLNS-VX-Gateway"}
    github_token = os.getenv("VX_GITHUB_TOKEN", "").strip()
    if github_token:
        headers["Authorization"] = "Bearer " + github_token
    req = urllib.request.Request(url, headers=headers)
    data = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=12) as response:
                data = json.loads(response.read(2_000_000))
            break
        except urllib.error.HTTPError as exc:
            rate_limited = exc.code == 429 or (exc.code == 403 and exc.headers.get("X-RateLimit-Remaining") == "0")
            if not rate_limited or attempt == 2:
                raise
            retry_after = exc.headers.get("Retry-After", "")
            try:
                delay = max(1, min(5, int(retry_after)))
            except ValueError:
                delay = 2 ** attempt
            time.sleep(delay)
    if data is None:
        raise RuntimeError("GITHUB_READ_FAILED")
    if data.get("type") != "file" or not data.get("content"):
        raise ValueError("GITHUB_FILE_NOT_TEXT")
    content = base64.b64decode(data["content"]).decode("utf-8")
    encoded_content = content.encode("utf-8")
    if len(encoded_content) > MAX_TOOL_RESULT_BYTES:
        content = encoded_content[:MAX_TOOL_RESULT_BYTES].decode("utf-8", errors="ignore") + "\n[TRUNCATED]"
    return {"path": path, "content": content, "sha": data.get("sha"), "content_sha256": hashlib.sha256(content.encode()).hexdigest()}

def cloud_fallback_allowed(body: dict[str, Any]) -> bool:
    cfg = POLICY.get("cloud_fallback", {})
    base = os.getenv("VX_FALLBACK_BASE_URL", "").rstrip("/")
    parsed = urllib.parse.urlparse(base)
    model_source = cfg.get("model_id_source", "VX_FALLBACK_MODEL")
    return bool(cfg.get("enabled") is True
                and cfg.get("requires_explicit_request_consent") is True
                and body.get("cloud_fallback_consent") is True
                and body.get("data_classification") == "public"
                and parsed.scheme == "https" and parsed.hostname
                and not parsed.username and not parsed.password
                and not parsed.query and not parsed.fragment
                and os.getenv("VX_FALLBACK_API_KEY")
                and os.getenv(model_source))

async def cloud_chat(messages: list[dict[str, Any]], request_body: dict[str, Any]) -> dict[str, Any]:
    if not os.getenv("VX_FALLBACK_API_KEY") or not os.getenv("VX_FALLBACK_MODEL"):
        raise RuntimeError("CLOUD_FALLBACK_NOT_CONFIGURED")
    base = os.getenv("VX_FALLBACK_BASE_URL", "").rstrip("/")
    if not base.startswith("https://"):
        raise RuntimeError("CLOUD_FALLBACK_URL_REJECTED")
    async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=False) as client:
        response = await client.post(base + "/chat/completions",
            headers={"Authorization": "Bearer " + os.environ["VX_FALLBACK_API_KEY"]},
            json={"model": os.environ["VX_FALLBACK_MODEL"], "messages": messages, "stream": False, **{k: request_body[k] for k in ("temperature", "top_p", "max_tokens", "max_completion_tokens", "stop", "seed") if k in request_body}})
        response.raise_for_status()
        data = response.json()
    content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
    return {"message": {"role": "assistant", "content": content}, "_vx_provider": "cloud_fallback"}

async def cloud_stream(messages: list[dict[str, Any]], request_body: dict[str, Any]):
    if not os.getenv("VX_FALLBACK_API_KEY") or not os.getenv("VX_FALLBACK_MODEL"):
        raise RuntimeError("CLOUD_FALLBACK_NOT_CONFIGURED")
    base = os.getenv("VX_FALLBACK_BASE_URL", "").rstrip("/")
    if not base.startswith("https://"):
        raise RuntimeError("CLOUD_FALLBACK_URL_REJECTED")
    async with httpx.AsyncClient(timeout=httpx.Timeout(TIMEOUT), follow_redirects=False) as client:
        async with client.stream("POST", base + "/chat/completions",
            headers={"Authorization": "Bearer " + os.environ["VX_FALLBACK_API_KEY"]},
            json={"model": os.environ["VX_FALLBACK_MODEL"], "messages": messages, "stream": True, **{k: request_body[k] for k in ("temperature", "top_p", "max_tokens", "max_completion_tokens", "stop", "seed") if k in request_body}}) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line or not line.startswith("data:"):
                    continue
                raw = line[5:].strip()
                if raw == "[DONE]":
                    break
                item = json.loads(raw)
                content = item.get("choices", [{}])[0].get("delta", {}).get("content") or ""
                if content:
                    yield {"message": {"content": content}}

def request_wants_github_tool(messages: list[dict[str, Any]]) -> bool:
    user_text = " ".join(
        item.get("content", "") for item in messages
        if isinstance(item, dict) and item.get("role") == "user" and isinstance(item.get("content"), str)
    )
    return bool(re.search(
        r"\b(github_read_file|github\.read_file|read (?:the )?(?:github|repository|repo) (?:file|readme))\b",
        user_text, re.IGNORECASE
    ))

async def ollama_stream(messages: list[dict[str, Any]], *, tools: bool, options: dict[str, Any] | None = None):
    global failure_count, circuit_open_until
    if not MODEL or not policy_allows_model(MODEL):
        raise RuntimeError("MODEL_NOT_ADMITTED")
    if time.monotonic() < circuit_open_until:
        raise RuntimeError("OLLAMA_CIRCUIT_OPEN")
    body: dict[str, Any] = {"model": MODEL, "messages": messages, "stream": True}
    if tools and policy_allows_tool(GITHUB_TOOL):
        body["tools"] = TOOL_DEF
    if options:
        body["options"] = options
    for attempt in range(RETRIES + 1):
        emitted = False
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(TIMEOUT)) as client:
                async with client.stream("POST", f"{OLLAMA_URL}/api/chat", json=body) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if not line:
                            continue
                        item = json.loads(line)
                        message = item.get("message") or {}
                        content = message.get("content") or ""
                        calls = message.get("tool_calls") or []
                        if content or calls:
                            emitted = True
                        yield item
            failure_count = 0
            return
        except Exception as exc:
            if emitted:
                raise
            if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code not in {408, 429} and exc.response.status_code < 500:
                raise
            failure_count += 1
            if failure_count >= CIRCUIT_FAILURE_THRESHOLD:
                circuit_open_until = time.monotonic() + CIRCUIT_COOLDOWN
            if attempt >= RETRIES:
                raise RuntimeError("OLLAMA_UNAVAILABLE") from exc
            await asyncio.sleep(0.25 * (2 ** attempt))

async def stream_completion(execution_id: str, messages: list[dict[str, Any]], request_body: dict[str, Any]):
    response_id = "chatcmpl-" + execution_id
    created = int(time.time())
    collected: list[str] = []
    served_model = MODEL
    def event(delta: dict[str, Any], finish: str | None = None) -> str:
        payload = {"id": response_id, "object": "chat.completion.chunk", "created": created,
                   "model": served_model, "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
        return "data: " + json.dumps(payload, ensure_ascii=False) + "\n\n"
    try:
        yield event({"role": "assistant"})
        async with asyncio.timeout(TIMEOUT):
          async with semaphore:
            tool_calls: list[dict[str, Any]] = []
            try:
                async for item in ollama_stream(messages, tools=request_wants_github_tool(messages), options=ollama_options(request_body)):
                    message = item.get("message") or {}
                    content = message.get("content") or ""
                    if content:
                        collected.append(content)
                        yield event({"content": content})
                    tool_calls.extend(message.get("tool_calls") or [])
            except RuntimeError:
                if collected or not cloud_fallback_allowed(request_body):
                    raise
                served_model = os.environ["VX_FALLBACK_MODEL"]
                record(execution_id, "provider_decision", "ALLOW", {"provider": "cloud_fallback", "model": served_model, "data_classification": "public"})
                async for item in cloud_stream(messages, request_body):
                    content = (item.get("message") or {}).get("content") or ""
                    if content:
                        collected.append(content)
                        yield event({"content": content})
            if tool_calls:
                if len(tool_calls) > 1:
                    raise RuntimeError("TOOL_CALL_LIMIT_EXCEEDED")
                fn = tool_calls[0].get("function") or {}
                if fn.get("name") != GITHUB_FUNCTION_NAME or not policy_allows_tool(GITHUB_TOOL):
                    record(execution_id, "tool_decision", "DENY", {"tool": str(fn.get("name", "unknown"))[:80]})
                    raise RuntimeError("TOOL_NOT_ADMITTED")
                grant = scoped_grant(execution_id, f"tool:{GITHUB_TOOL}")
                if not grant_valid(grant, execution_id, f"tool:{GITHUB_TOOL}"):
                    raise RuntimeError("TOOL_GRANT_INVALID")
                args = fn.get("arguments") or {}
                if isinstance(args, str):
                    args = json.loads(args)
                if not isinstance(args, dict) or set(args) != {"path"}:
                    raise RuntimeError("TOOL_ARGUMENTS_INVALID")
                record(execution_id, "tool_decision", "ALLOW", {"tool": GITHUB_TOOL, "expires_at": grant["expires_at"]})
                result = await invoke_mcp_tool(execution_id, args)
                record(execution_id, "tool_result", "SUCCESS", {"tool": GITHUB_TOOL, "path": result["path"], "result_sha256": result["content_sha256"]})
                tool_messages = list(messages)
                tool_messages.append({"role": "assistant", "content": "", "tool_calls": [tool_calls[0]]})
                tool_messages.append({"role": "tool", "content": json.dumps(result, ensure_ascii=False), "name": GITHUB_FUNCTION_NAME, "tool_name": GITHUB_FUNCTION_NAME})
                async for item in ollama_stream(tool_messages, tools=False, options=ollama_options(request_body)):
                    content = (item.get("message") or {}).get("content") or ""
                    if content:
                        collected.append(content)
                        yield event({"content": content})
        output = "".join(collected)
        output_hash = hashlib.sha256(output.encode()).hexdigest()
        record(execution_id, "verification", "VERIFIED", {"response_sha256": output_hash, "nonempty": bool(output)})
        record(execution_id, "result", "SUCCESS", {"response_sha256": output_hash})
        yield event({}, "stop")
        yield "data: [DONE]\n\n"
    except Exception as exc:
        record(execution_id, "result", "FAILED", {"reason": type(exc).__name__})
        error = {"error": {"message": str(exc)[:120], "type": "vx_gateway_error"}}
        yield "data: " + json.dumps(error) + "\n\n"
        yield "data: [DONE]\n\n"
    finally:
        try:
            admission_queue.get_nowait()
            admission_queue.task_done()
        except asyncio.QueueEmpty:
            pass

async def ollama_chat(messages: list[dict[str, Any]], *, tools: bool, options: dict[str, Any] | None = None, stream: bool = False) -> dict[str, Any]:
    global failure_count, circuit_open_until
    if not MODEL or not policy_allows_model(MODEL):
        raise RuntimeError("MODEL_NOT_ADMITTED")
    if time.monotonic() < circuit_open_until:
        raise RuntimeError("OLLAMA_CIRCUIT_OPEN")
    body: dict[str, Any] = {"model": MODEL, "messages": messages, "stream": False}
    if tools:
        body["tools"] = TOOL_DEF
    if options:
        body["options"] = options
    last: Exception | None = None
    for attempt in range(RETRIES + 1):
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT) as client:
                response = await client.post(f"{OLLAMA_URL}/api/chat", json=body)
                response.raise_for_status()
                result = response.json()
            failure_count = 0
            return result
        except Exception as exc:
            if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code not in {408, 429} and exc.response.status_code < 500:
                raise
            last = exc
            failure_count += 1
            if failure_count >= CIRCUIT_FAILURE_THRESHOLD:
                circuit_open_until = time.monotonic() + CIRCUIT_COOLDOWN
            if attempt < RETRIES:
                await asyncio.sleep(0.25 * (2 ** attempt))
    raise RuntimeError("OLLAMA_UNAVAILABLE") from last

@asynccontextmanager
async def lifespan(app: FastAPI):
    global ledger
    ledger = DurableEventStore(LEDGER_PATH)
    if not ledger.verify_integrity():
        raise RuntimeError("LEDGER_INTEGRITY_FAILURE")
    yield
    ledger.close()

app = FastAPI(title="VAIXLNS VX Gateway", version="0.1.0", lifespan=lifespan)

async def invoke_mcp_tool(execution_id: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Invoke the registered MCP tool through Streamable HTTP JSON-RPC."""
    payload = {"jsonrpc": "2.0", "id": execution_id, "method": "tools/call",
               "params": {"name": GITHUB_TOOL, "arguments": arguments,
                          "execution_id": execution_id}}
    headers = {"Authorization": "Bearer " + API_KEY}
    if os.getenv("VX_MCP_INTERNAL_TRANSPORT", "asgi").lower() == "http":
        async with httpx.AsyncClient(timeout=TOOL_TIMEOUT + 2, trust_env=False) as client:
            response = await client.post("http://127.0.0.1:8000/mcp", headers=headers, json=payload)
    else:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://vx-gateway",
                                     timeout=TOOL_TIMEOUT + 2, trust_env=False) as client:
            response = await client.post("/mcp", headers=headers, json=payload)
    response.raise_for_status()
    envelope = response.json()
    result = envelope.get("result") or {}
    if envelope.get("error") or result.get("isError"):
        raise RuntimeError("MCP_TOOL_EXECUTION_FAILED")
    content = result.get("content") or []
    if not content or not isinstance(content[0].get("text"), str):
        raise RuntimeError("MCP_TOOL_RESULT_INVALID")
    decoded = json.loads(content[0]["text"])
    if not isinstance(decoded, dict) or not isinstance(decoded.get("content"), str):
        raise RuntimeError("MCP_TOOL_RESULT_INVALID")
    return decoded

@app.get("/health")
async def health():
    return {"status": "ok", "model_configured": bool(MODEL), "ledger_integrity": bool(ledger and ledger.verify_integrity())}

@app.get("/v1/models")
async def models(authorization: str | None = Header(default=None)):
    execution_id = str(uuid.uuid4())
    record(execution_id, "request", "RECEIVED", {"route": "/v1/models"})
    if not auth_ok(authorization):
        record(execution_id, "decision", "DENY", {"reason": "UNAUTHORIZED"})
        record(execution_id, "result", "REJECTED", {"reason": "UNAUTHORIZED"})
        raise HTTPException(401, "UNAUTHORIZED")
    if not MODEL or not policy_allows_model(MODEL):
        record(execution_id, "decision", "DENY", {"reason": "MODEL_NOT_ADMITTED"})
        record(execution_id, "result", "SUCCESS", {"model_count": 0})
        return {"object": "list", "data": []}
    record(execution_id, "decision", "ALLOW", {"capability": "model:ollama"})
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.get(f"{OLLAMA_URL}/api/tags")
            response.raise_for_status()
            available = {x.get("name") for x in response.json().get("models", [])}
    except Exception:
        record(execution_id, "result", "FAILED", {"reason": "OLLAMA_UNAVAILABLE"})
        raise HTTPException(503, "OLLAMA_UNAVAILABLE")
    data = ([{"id": MODEL, "object": "model", "created": 0, "owned_by": "ollama"}] if MODEL in available else [])
    record(execution_id, "result", "SUCCESS", {"model_count": len(data), "model_ids_sha256": digest([MODEL] if data else [])})
    return {"object": "list", "data": data}

@app.post("/v1/chat/completions")
async def completions(request: Request, authorization: str | None = Header(default=None)):
    execution_id = str(uuid.uuid4())
    if not auth_ok(authorization):
        record(execution_id, "request", "RECEIVED", {"route": "/v1/chat/completions"})
        record(execution_id, "decision", "DENY", {"reason": "UNAUTHORIZED"})
        record(execution_id, "result", "REJECTED", {"reason": "UNAUTHORIZED"})
        raise HTTPException(401, "UNAUTHORIZED")
    try:
        body = await request.json()
    except Exception:
        record(execution_id, "request", "RECEIVED", {"route": "/v1/chat/completions", "body": "INVALID_JSON"})
        record(execution_id, "decision", "DENY", {"reason": "INVALID_JSON"})
        record(execution_id, "result", "REJECTED", {"reason": "INVALID_JSON"})
        raise HTTPException(400, "INVALID_REQUEST")
    if not isinstance(body, dict):
        record(execution_id, "request", "RECEIVED", {"route": "/v1/chat/completions", "body": "INVALID_SHAPE"})
        record(execution_id, "decision", "DENY", {"reason": "INVALID_SHAPE"})
        record(execution_id, "result", "REJECTED", {"reason": "INVALID_SHAPE"})
        raise HTTPException(400, "INVALID_REQUEST")
    messages = body.get("messages")
    requested_model = body.get("model", MODEL)
    record(execution_id, "request", "RECEIVED", {"route": "/v1/chat/completions", "model": str(requested_model)[:120], "message_count": len(messages) if isinstance(messages, list) else 0, "input_sha256": digest(messages)})
    if requested_model != MODEL or not policy_allows_model(MODEL):
        record(execution_id, "decision", "DENY", {"reason": "MODEL_NOT_ADMITTED"})
        record(execution_id, "result", "REJECTED", {"reason": "MODEL_NOT_ADMITTED"})
        raise HTTPException(403, "MODEL_NOT_ADMITTED")
    if not isinstance(messages, list) or not messages:
        record(execution_id, "decision", "DENY", {"reason": "MESSAGES_REQUIRED"})
        record(execution_id, "result", "REJECTED", {"reason": "MESSAGES_REQUIRED"})
        raise HTTPException(400, "MESSAGES_REQUIRED")
    grant = scoped_grant(execution_id, "model:ollama")
    if not grant_valid(grant, execution_id, "model:ollama"):
        record(execution_id, "decision", "DENY", {"reason": "MODEL_SCOPE_INVALID"})
        record(execution_id, "result", "REJECTED", {"reason": "MODEL_SCOPE_INVALID"})
        raise HTTPException(403, "MODEL_SCOPE_INVALID")
    record(execution_id, "decision", "ALLOW", {"capability": "model:ollama", "expires_at": grant["expires_at"]})
    try:
        admission_queue.put_nowait(execution_id)
    except asyncio.QueueFull:
        record(execution_id, "result", "REJECTED", {"reason": "QUEUE_FULL"})
        raise HTTPException(429, "QUEUE_FULL")
    if body.get("stream") is True:
        return StreamingResponse(stream_completion(execution_id, messages, body), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
    served_model = MODEL
    try:
        async with semaphore:
            try:
                first = await asyncio.wait_for(ollama_chat(messages, tools=request_wants_github_tool(messages), options=ollama_options(body)), timeout=TIMEOUT + 2)
            except (RuntimeError, asyncio.TimeoutError):
                if not cloud_fallback_allowed(body):
                    raise
                first = await asyncio.wait_for(cloud_chat(messages, body), timeout=TIMEOUT + 2)
                served_model = os.environ["VX_FALLBACK_MODEL"]
                record(execution_id, "provider_decision", "ALLOW", {"provider": "cloud_fallback", "model": served_model, "data_classification": "public"})
            calls = first.get("message", {}).get("tool_calls", []) or []
            if calls:
                if len(calls) > 1:
                    record(execution_id, "tool_decision", "DENY", {"reason": "TOOL_CALL_LIMIT_EXCEEDED"})
                    raise HTTPException(403, "TOOL_CALL_LIMIT_EXCEEDED")
                tool_messages = list(messages)
                if not policy_allows_tool(GITHUB_TOOL):
                    record(execution_id, "tool_decision", "DENY", {"tool": GITHUB_TOOL})
                    raise HTTPException(403, "TOOL_NOT_ADMITTED")
                tool_grant = scoped_grant(execution_id, f"tool:{GITHUB_TOOL}")
                for call in calls[:1]:
                    fn = call.get("function", {})
                    if fn.get("name") != GITHUB_FUNCTION_NAME or not grant_valid(tool_grant, execution_id, f"tool:{GITHUB_TOOL}"):
                        record(execution_id, "tool_decision", "DENY", {"tool": fn.get("name", "unknown")})
                        raise HTTPException(403, "TOOL_NOT_ADMITTED")
                    args = fn.get("arguments", {})
                    if isinstance(args, str):
                        try:
                            args = json.loads(args)
                        except ValueError:
                            raise HTTPException(400, "TOOL_ARGUMENTS_INVALID")
                    if not isinstance(args, dict) or set(args) != {"path"} or not isinstance(args.get("path"), str):
                        raise HTTPException(400, "TOOL_ARGUMENTS_INVALID")
                    record(execution_id, "tool_decision", "ALLOW", {"tool": GITHUB_TOOL, "expires_at": tool_grant["expires_at"]})
                    tool_result = await invoke_mcp_tool(execution_id, args)
                    record(execution_id, "tool_result", "SUCCESS", {"tool": GITHUB_TOOL, "path": tool_result["path"], "result_sha256": tool_result["content_sha256"]})
                    tool_messages.append({"role": "assistant", "content": "", "tool_calls": calls[:1]})
                    tool_messages.append({"role": "tool", "content": json.dumps(tool_result, ensure_ascii=False), "name": GITHUB_FUNCTION_NAME, "tool_name": GITHUB_FUNCTION_NAME})
                final = await asyncio.wait_for(ollama_chat(tool_messages, tools=False, options=ollama_options(body)), timeout=TIMEOUT + 2)
            else:
                final = first
        text = final.get("message", {}).get("content", "")
        if not isinstance(text, str):
            raise RuntimeError("MODEL_RESPONSE_INVALID")
        prompt_tokens = int(first.get("prompt_eval_count", 0) or 0)
        completion_tokens = int(first.get("eval_count", 0) or 0)
        if calls and final is not first:
            prompt_tokens += int(final.get("prompt_eval_count", 0) or 0)
            completion_tokens += int(final.get("eval_count", 0) or 0)
        record(execution_id, "verification", "VERIFIED", {"response_sha256": hashlib.sha256(text.encode()).hexdigest(), "nonempty": bool(text)})
        record(execution_id, "result", "SUCCESS", {"response_sha256": hashlib.sha256(text.encode()).hexdigest()})
    except HTTPException as exc:
        record(execution_id, "result", "REJECTED", {"reason": str(exc.detail)[:100]})
        raise
    except asyncio.TimeoutError:
        record(execution_id, "result", "TIMED_OUT", {"reason": "REQUEST_TIMEOUT"})
        raise HTTPException(504, "REQUEST_TIMEOUT")
    except Exception as exc:
        record(execution_id, "result", "FAILED", {"reason": str(exc)[:100]})
        raise HTTPException(503, "INFERENCE_FAILED")
    finally:
        admission_queue.get_nowait()
        admission_queue.task_done()
    response_id = "chatcmpl-" + execution_id
    if body.get("stream") is True:
        async def event_stream():
            yield "data: " + json.dumps({"id": response_id, "object": "chat.completion.chunk", "created": int(time.time()), "model": MODEL, "choices": [{"index": 0, "delta": {"role": "assistant"}, "finish_reason": None}]}) + "\n\n"
            for offset in range(0, len(text), 48):
                chunk = text[offset:offset+48]
                yield "data: " + json.dumps({"id": response_id, "object": "chat.completion.chunk", "created": int(time.time()), "model": MODEL, "choices": [{"index": 0, "delta": {"content": chunk}, "finish_reason": None}]}, ensure_ascii=False) + "\n\n"
            yield "data: " + json.dumps({"id": response_id, "object": "chat.completion.chunk", "created": int(time.time()), "model": MODEL, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}) + "\n\n"
            yield "data: [DONE]\n\n"
        return StreamingResponse(event_stream(), media_type="text/event-stream")
    return JSONResponse({"id": response_id, "object": "chat.completion", "created": int(time.time()), "model": served_model, "choices": [{"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": "stop"}], "usage": {"prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens, "total_tokens": prompt_tokens + completion_tokens}})


@app.post("/mcp")
async def mcp_endpoint(request: Request, authorization: str | None = Header(default=None)):
    """Stateless Streamable-HTTP JSON-RPC surface for one read-only GitHub MCP tool."""
    if not auth_ok(authorization):
        denied_id = str(uuid.uuid4())
        record(denied_id, "mcp_request", "RECEIVED", {"reason": "AUTH_CHECK"})
        record(denied_id, "mcp_decision", "DENY", {"reason": "UNAUTHORIZED"})
        record(denied_id, "mcp_result", "REJECTED", {"reason": "UNAUTHORIZED"})
        raise HTTPException(401, "UNAUTHORIZED")
    try:
        rpc = await request.json()
    except Exception:
        denied_id = str(uuid.uuid4())
        record(denied_id, "mcp_request", "RECEIVED", {"body": "INVALID_JSON"})
        record(denied_id, "mcp_decision", "DENY", {"reason": "INVALID_JSON"})
        record(denied_id, "mcp_result", "REJECTED", {"reason": "INVALID_JSON"})
        raise HTTPException(400, "INVALID_JSON_RPC")
    if not isinstance(rpc, dict):
        denied_id = str(uuid.uuid4())
        record(denied_id, "mcp_request", "RECEIVED", {"body": "INVALID_SHAPE"})
        record(denied_id, "mcp_decision", "DENY", {"reason": "INVALID_SHAPE"})
        record(denied_id, "mcp_result", "REJECTED", {"reason": "INVALID_SHAPE"})
        raise HTTPException(400, "INVALID_JSON_RPC")
    method = rpc.get("method")
    request_id = rpc.get("id")
    params = rpc.get("params") or {}
    if not isinstance(params, dict):
        denied_id = str(uuid.uuid4())
        record(denied_id, "mcp_request", "RECEIVED", {"method": str(method)[:80], "params": "INVALID_SHAPE"})
        record(denied_id, "mcp_decision", "DENY", {"reason": "INVALID_PARAMS"})
        record(denied_id, "mcp_result", "REJECTED", {"reason": "INVALID_PARAMS"})
        raise HTTPException(400, "INVALID_JSON_RPC_PARAMS")
    supplied_execution_id = params.get("execution_id")
    try:
        mcp_execution_id = str(uuid.UUID(str(supplied_execution_id))) if supplied_execution_id else str(uuid.uuid4())
    except (ValueError, TypeError, AttributeError):
        mcp_execution_id = str(uuid.uuid4())
    record(mcp_execution_id, "mcp_request", "RECEIVED", {"method": str(method)[:80], "rpc_id_hash": digest(request_id)})
    if method == "notifications/initialized":
        from fastapi import Response
        record(mcp_execution_id, "mcp_decision", "ALLOW", {"method": "notifications/initialized"})
        record(mcp_execution_id, "mcp_result", "SUCCESS", {"method": "notifications/initialized"})
        return Response(status_code=202)
    if method == "initialize":
        record(mcp_execution_id, "mcp_decision", "ALLOW", {"method": "initialize"})
        record(mcp_execution_id, "mcp_result", "SUCCESS", {"method": "initialize"})
        return {"jsonrpc": "2.0", "id": request_id, "result": {
            "protocolVersion": params.get("protocolVersion", "2025-03-26"),
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": "vaixlns-github-readonly", "version": "0.1.0"}
        }}
    if method == "ping":
        record(mcp_execution_id, "mcp_decision", "ALLOW", {"method": "ping"})
        record(mcp_execution_id, "mcp_result", "SUCCESS", {"method": "ping"})
        return {"jsonrpc": "2.0", "id": request_id, "result": {}}
    if method == "tools/list":
        if not policy_allows_tool(GITHUB_TOOL):
            record(mcp_execution_id, "mcp_decision", "DENY", {"method": "tools/list"})
            record(mcp_execution_id, "mcp_result", "DENIED", {"method": "tools/list"})
            return {"jsonrpc": "2.0", "id": request_id, "result": {"tools": []}}
        record(mcp_execution_id, "mcp_decision", "ALLOW", {"method": "tools/list"})
        record(mcp_execution_id, "mcp_result", "SUCCESS", {"method": "tools/list"})
        return {"jsonrpc": "2.0", "id": request_id, "result": {"tools": [{
            "name": GITHUB_TOOL,
            "description": "Read a bounded UTF-8 file from the fixed VAIXLNS-unified GitHub repository. No write operations.",
            "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"], "additionalProperties": False}
        }]}}
    if method == "tools/call":
        execution_id = mcp_execution_id
        name = params.get("name")
        args = params.get("arguments") or {}
        if name != GITHUB_TOOL or not isinstance(args, dict) or set(args) != {"path"} or not policy_allows_tool(GITHUB_TOOL):
            record(execution_id, "mcp_decision", "DENY", {"tool": str(name)[:80]})
            record(execution_id, "mcp_result", "REJECTED", {"reason": "TOOL_NOT_ADMITTED"})
            return {"jsonrpc": "2.0", "id": request_id, "result": {"isError": True, "content": [{"type": "text", "text": "TOOL_NOT_ADMITTED"}]}}
        grant = scoped_grant(execution_id, f"tool:{GITHUB_TOOL}")
        if not grant_valid(grant, execution_id, f"tool:{GITHUB_TOOL}"):
            record(execution_id, "mcp_decision", "DENY", {"tool": str(name)[:80]})
            record(execution_id, "mcp_result", "REJECTED", {"reason": "TOOL_GRANT_INVALID"})
            return {"jsonrpc": "2.0", "id": request_id, "result": {"isError": True, "content": [{"type": "text", "text": "TOOL_NOT_ADMITTED"}]}}
        record(execution_id, "mcp_decision", "ALLOW", {"tool": GITHUB_TOOL, "expires_at": grant["expires_at"]})
        try:
            result = await asyncio.wait_for(asyncio.to_thread(github_read, args["path"]), timeout=TOOL_TIMEOUT)
            record(execution_id, "mcp_result", "SUCCESS", {"tool": GITHUB_TOOL, "path": result["path"], "result_sha256": result["content_sha256"]})
            return {"jsonrpc": "2.0", "id": request_id, "result": {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}], "isError": False}}
        except Exception as exc:
            record(execution_id, "mcp_result", "FAILED", {"tool": GITHUB_TOOL, "reason": type(exc).__name__})
            return {"jsonrpc": "2.0", "id": request_id, "result": {"isError": True, "content": [{"type": "text", "text": "GITHUB_READ_FAILED"}]}}
    record(mcp_execution_id, "mcp_decision", "DENY", {"method": str(method)[:80]})
    record(mcp_execution_id, "mcp_result", "REJECTED", {"reason": "METHOD_NOT_FOUND"})
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32601, "message": "METHOD_NOT_FOUND"}}
