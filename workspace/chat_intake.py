"""Chat-native intake for authorized website snapshots.

The chat supplies intent and a URL; users do not manually add a repository.
This adapter currently executes static website capture. Repository imports and
dynamic application reconstruction remain separate, explicitly unsupported
adapters until their isolation and provenance controls are implemented.
"""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
import re
from typing import Any

from website_intelligence.capture import CapturePolicy, WebsiteIntelligence, CaptureDenied


_URL_RE = re.compile(r"https?://[^\\s<>\"']+", re.IGNORECASE)


class ChatIntakeError(ValueError):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def extract_single_url(prompt: str) -> str:
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 20_000:
        raise ChatIntakeError("PROMPT_INVALID")
    urls = _URL_RE.findall(prompt)
    # Trim common punctuation copied at the end of a sentence.
    urls = [url.rstrip(".,;:!?)】》") for url in urls]
    if len(urls) != 1:
        raise ChatIntakeError("EXACTLY_ONE_SOURCE_URL_REQUIRED")
    return urls[0]


def capture_from_chat(
    prompt: str,
    workspace_root: str | Path,
    *,
    authorized: bool,
    respect_robots: bool = True,
) -> dict[str, Any]:
    if not authorized:
        raise ChatIntakeError("EXPLICIT_SOURCE_AUTHORIZATION_REQUIRED")
    source_url = extract_single_url(prompt)
    root = Path(workspace_root).resolve()
    target_root = (root / "artifacts" / "chat-clones").resolve()
    if not target_root.is_relative_to(root):
        raise ChatIntakeError("OUTPUT_PATH_OUTSIDE_WORKSPACE")
    capture_key = sha256(source_url.encode("utf-8")).hexdigest()[:20]
    output = target_root / ("site-" + capture_key)
    try:
        report = WebsiteIntelligence(CapturePolicy(
            authorized=True,
            max_pages=40,
            max_resources=400,
            max_resource_bytes=5_000_000,
            max_total_bytes=50_000_000,
            timeout_seconds=15,
            respect_robots=respect_robots,
        )).capture(source_url, output)
    except CaptureDenied as exc:
        raise ChatIntakeError(str(exc)) from None
    return {
        "source_type": "website",
        "capture": report.to_dict(),
        "workspace_relative_path": output.relative_to(root).as_posix(),
        "next_capabilities": {
            "editable_in_repository_ide": True,
            "static_snapshot_only": True,
            "dynamic_runtime_reconstruction": False,
            "repository_import": "NOT_IMPLEMENTED",
        },
    }
