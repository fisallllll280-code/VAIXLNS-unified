"""Local-only OpenAI-compatible inference adapter."""
from __future__ import annotations
import ipaddress, json, os
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse, urlunparse
from urllib.request import HTTPRedirectHandler, Request, build_opener
from typing import Any

class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

class ProviderUnavailable(RuntimeError):
    pass

class LocalProvider:
    def __init__(self, base_url: str | None = None, model: str | None = None,
                 timeout: float = 4.0, max_response_bytes: int = 1_000_000):
        self.base_url = (base_url if base_url is not None else os.getenv("VAIXLNS_LOCAL_LLM_BASE_URL", "")).strip().rstrip("/")
        self.model = (model if model is not None else os.getenv("VAIXLNS_LOCAL_LLM_MODEL", "")).strip()
        self.timeout = max(0.5, min(float(timeout), 15.0))
        self.max_response_bytes = max(1024, min(int(max_response_bytes), 2_000_000))

    def _validated_base(self) -> str:
        if not self.base_url:
            raise ProviderUnavailable("LOCAL_PROVIDER_NOT_CONFIGURED")
        parsed = urlparse(self.base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ProviderUnavailable("LOCAL_PROVIDER_URL_INVALID")
        host = parsed.hostname.lower()
        try:
            loopback = ipaddress.ip_address(host).is_loopback
        except ValueError:
            loopback = host == "localhost"
        allowed_hosts = {item.strip().lower() for item in os.getenv("VAIXLNS_LOCAL_LLM_ALLOWED_HOSTS", "").split(",") if item.strip()}
        if not loopback and host not in allowed_hosts:
            raise ProviderUnavailable("LOCAL_PROVIDER_MUST_USE_LOOPBACK_OR_ALLOWLISTED_HOST")
        return urlunparse((parsed.scheme, parsed.netloc, parsed.path.rstrip("/"), "", "", ""))

    def status(self) -> dict[str, Any]:
        configured = bool(self.base_url)
        try:
            base = self._validated_base() if configured else None
            state, error = ("configured_not_probed" if base else "not_configured"), None
        except ProviderUnavailable as exc:
            base, state, error = None, "blocked_configuration", str(exc)
        return {"id":"local-openai-compatible","name":"Local OpenAI-compatible inference",
                "state":state,"model_configured":bool(self.model),"model":self.model or None,
                "base_url_configured":configured,"base_url":base,"paid_calls_enabled":False,
                "automatic_fallback":False,"error":error}

    def _request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        base = self._validated_base()
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
        request = Request(base + path, data=body, method=method, headers={
            "Accept":"application/json", **({"Content-Type":"application/json"} if body is not None else {})})
        try:
            with build_opener(_NoRedirect).open(request, timeout=self.timeout) as response:
                raw = response.read(self.max_response_bytes + 1)
        except HTTPError as exc:
            raise ProviderUnavailable(f"LOCAL_PROVIDER_HTTP_{exc.code}") from None
        except (URLError, TimeoutError, OSError):
            raise ProviderUnavailable("LOCAL_PROVIDER_UNREACHABLE") from None
        if len(raw) > self.max_response_bytes:
            raise ProviderUnavailable("LOCAL_PROVIDER_RESPONSE_TOO_LARGE")
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ProviderUnavailable("LOCAL_PROVIDER_INVALID_JSON") from None
        if not isinstance(data, dict):
            raise ProviderUnavailable("LOCAL_PROVIDER_INVALID_RESPONSE")
        return data

    def probe(self) -> dict[str, Any]:
        base = self._validated_base()
        last_error = "LOCAL_PROVIDER_UNREACHABLE"
        for path in ("/v1/models", "/api/tags"):
            try:
                payload = self._request("GET", path)
                models = payload.get("data", payload.get("models", []))
                return {**self.status(),"state":"healthy","probe_path":path,
                        "model_count":len(models) if isinstance(models,list) else None,
                        "checked_base_url":base}
            except ProviderUnavailable as exc:
                last_error = str(exc)
                if last_error not in {"LOCAL_PROVIDER_HTTP_404","LOCAL_PROVIDER_HTTP_405"}:
                    break
        return {**self.status(),"state":"unreachable","error":last_error}

    def infer(self, prompt: str, model: str | None = None) -> dict[str, Any]:
        prompt = prompt.strip()
        if not prompt: raise ProviderUnavailable("PROMPT_REQUIRED")
        self._validated_base()
        if len(prompt) > 8000: raise ProviderUnavailable("PROMPT_TOO_LONG")
        selected_model = (model or self.model).strip()
        if not selected_model or len(selected_model) > 200:
            raise ProviderUnavailable("LOCAL_MODEL_NOT_CONFIGURED")
        response = self._request("POST","/v1/chat/completions",{
            "model":selected_model,"messages":[{"role":"user","content":prompt}],
            "temperature":0,"max_tokens":512})
        choices = response.get("choices")
        if not isinstance(choices,list) or not choices or not isinstance(choices[0],dict):
            raise ProviderUnavailable("LOCAL_PROVIDER_NO_COMPLETION")
        message = choices[0].get("message",{})
        content = message.get("content") if isinstance(message,dict) else None
        if not isinstance(content,str): raise ProviderUnavailable("LOCAL_PROVIDER_INVALID_COMPLETION")
        return {"provider_id":"local-openai-compatible","model":selected_model,"content":content,
                "usage":response.get("usage") if isinstance(response.get("usage"),dict) else None,
                "paid_calls":False,"automatic_fallback":False}
