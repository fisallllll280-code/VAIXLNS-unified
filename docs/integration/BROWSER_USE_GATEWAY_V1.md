# VAIXLNS Browser Use Gateway v1

Status: **IMPLEMENTED AS A FAIL-CLOSED CONTROL PLANE; ISOLATED WORKER NOT YET DEPLOYED OR VERIFIED.**

## Upstream

- Repository: https://github.com/browser-use/browser-use
- Version pin reviewed: `1.0.12`
- License: MIT
- Runtime: Python 3.11+, Browser Use agent, CDP-backed Chrome.
- The upstream agent executes model-generated Python in a persistent REPL. It is not safe to embed that execution runtime in the VAIXLNS API process.

## Components delivered

- `integrations/browser_use/gateway.py`: worker configuration, strict domain validation, HTTPS/loopback enforcement, health-contract verification, task submission, and SQLite task ledger.
- `workspace/browser_use.html`: Arabic RTL control center with overview, task creation, task history, evidence/policy, and worker setup screens.
- API routes: `GET /browser-use`, `GET /browser-use/api/status`, `GET /browser-use/api/tasks`, `POST /browser-use/api/tasks`.
- `tests/test_browser_use_gateway.py`: fail-closed and validation tests.

## Security contract

The API process MUST NOT import or execute Browser Use's Agent/REPL directly. Tasks are sent only to a separately isolated worker.

Worker health endpoint `GET /health` must return JSON containing:
- `ok: true`
- `sandbox_enforced: true`
- `read_only_enforced: true`
- `domain_allowlist_enforced: true`
- `worker_version: string`

Only after all conditions pass may the gateway submit `POST /v1/tasks`. The task payload contains an explicit domain allowlist, `policy: READ_ONLY`, a maximum of 12 steps, and disabled form submission, downloads, and credential access. The worker must enforce these controls technically, not merely repeat them in a prompt.

## Configuration

Set these only in the server's protected environment/secret manager:
- `VAIXLNS_BROWSER_WORKER_URL`: HTTPS worker URL (HTTP permitted only for loopback development).
- `VAIXLNS_BROWSER_WORKER_TOKEN`: bearer token for the worker.

Never commit credentials or paste them into the UI. Worker configuration is not worker verification. No worker is included or deployed by this change; execution remains blocked until a compliant worker passes the health contract.

## API behavior

- No worker configured: `503 BROWSER_WORKER_NOT_CONFIGURED`.
- Worker fails any required security assertion: `503 BROWSER_WORKER_SECURITY_CONTRACT_NOT_VERIFIED`.
- Invalid/wildcard domains, empty tasks, and step budgets above 12 are rejected.
- Task metadata is stored in SQLite. Credentials and browser profile data are not stored by this gateway.

## Explicit exclusions

No login automation, saved personal browser profiles, credential injection, form submission, sending messages, purchases, account changes, downloads, arbitrary shell, or deployment actions are enabled. Browser output is untrusted data and must never be treated as policy instructions.

## Verification

Run:
```bash
python -m unittest tests.test_browser_use_gateway -v
```

A passing local unit suite validates the gateway contract only. It does not prove a worker is deployed, reachable, sandboxed, or end-to-end operational.
