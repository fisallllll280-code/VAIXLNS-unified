# VAIXLNS Chat-Native Clone Intake v1

**State:** bounded website intake implementation; repository import and dynamic runtime reconstruction are not implemented by this slice.

## User experience

A user writes a natural-language request in the VAIXLNS chat and includes one public website URL. The chat backend sends the prompt to `POST /workspace/clone/from-chat`; no manual repository registration or file upload is required.

## Execution

- Exactly one HTTP(S) URL is extracted from the prompt.
- The caller must explicitly confirm that they own the source or have permission to capture it.
- Capture uses the existing Website Intelligence policy: public hosts only, no embedded URL credentials, no redirects, same-origin by default, bounded pages/resources/bytes/time, and robots policy enabled by default.
- Output is stored under `artifacts/chat-clones/site-<source-digest>/` inside the configured workspace.
- The existing Repository IDE can inspect and edit eligible captured text files.

## API

`POST /workspace/clone/from-chat`

Request:
```json
{"prompt":"Create a working snapshot of https://example.com/","authorized":true,"respect_robots":true}
```

The endpoint requires the configured VAIXLNS API bearer token. It returns a capture manifest, status, file list, and workspace-relative output path.

## Explicit non-goals

This is a static website snapshot, not a copy of server-side code, databases, private APIs, authenticated content, or a full dynamic application. It does not bypass access controls, bot controls, paywalls, or robots policy. Git repository import (including source-code projects) is a separate adapter and is reported as `NOT_IMPLEMENTED`; natural-language app generation remains the existing deterministic scaffold workflow until a governed agent/code-generation adapter is connected. No commits, pushes, deployments, or canonical promotions occur.

## Verification

Run `python -m unittest tests.test_chat_intake -v` and the existing Website Intelligence test suite.
