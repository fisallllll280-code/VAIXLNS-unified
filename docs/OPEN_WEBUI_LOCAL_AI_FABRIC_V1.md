# VAIXLNS Local AI Fabric — Open WebUI Integration V1

**Contract:** `VAIXLNS-LOCAL-AI-FABRIC-001`  
**Status:** SANDBOX FOUNDATION — NOT PRODUCTION / NOT CANONICAL  
**Implementation branch:** `feat/open-webui-local-ai-fabric-v1`

## Purpose

Admit Open WebUI as a replaceable, self-hosted user interface for local model workflows. Ollama serves local models. VAIXLNS remains the authority for policy, execution, evidence, and canonical promotion.

## Existing-repository fit

This extends the existing AI connectivity contract, model capability registry, connector admission rules, and audit-ledger direction. It does not create another model registry or identity authority.

## V1 deployment surface

- `infra/open_webui/docker-compose.yml`: two-container sandbox, persistent named volumes, no published Ollama port, UI bound to loopback.
- `infra/open_webui/.env.example`: placeholders only; the operator must supply verified image digests and a locally generated secret.
- `config/open_webui_local_ai_fabric.v1.json`: machine-readable security and admission contract.
- `tests/test_open_webui_fabric_contract.py`: static regression checks for security defaults.

## Important boundary — not yet a governed inference path

In this first foundation, Open WebUI talks directly to Ollama on the private Compose network. That means model requests do **not** yet pass through the VAIXLNS VX policy gate or immutable AI request ledger. Therefore:

- use synthetic or non-sensitive test data only;
- do not connect company knowledge bases, private repositories, or production tools;
- do not expose Ollama to the host/LAN;
- keep the UI on loopback unless a separately reviewed private access layer and TLS are configured;
- do not claim that a local model is governed by VAIXLNS merely because it is displayed in this UI.

The next integration gate is an OpenAI-compatible VAIXLNS gateway that authenticates the caller, checks model and tool capabilities, enforces policy, records request/response evidence with redaction, and only then forwards to Ollama. Once that path is tested, Open WebUI should point to the VAIXLNS gateway instead of connecting directly to Ollama.

## Secure bootstrap

1. Copy `.env.example` to `.env` locally. Never commit the populated file.
2. Replace both image placeholders with verified immutable digests. Do not deploy floating tags.
3. Generate a unique `WEBUI_SECRET_KEY` locally and store it only in the local secret store.
4. Review the Compose file and run `docker compose config` before starting.
5. Start the stack in a trusted local environment.
6. Create the initial administrator using the documented Open WebUI bootstrap flow. Public signup is disabled and new-user role defaults to pending.
7. Pull only approved models. Verify local inference after model download.
8. For an offline operation test, disconnect external network access after all required images/models are present; confirm the local UI and model still work.
9. Preserve the Open WebUI attribution and comply with the exact license for the version selected.

## Security defaults

- Authentication on; public signup off.
- UI bound to `127.0.0.1`; Ollama port not published.
- Plugins, code execution, code interpreter, and automatic pip dependency installation disabled.
- Persistent model and UI data stored in named volumes.
- Image tags are not accepted as production pins; immutable digests are required.
- No secrets in Git, prompts, event payloads, or logs.

## License and branding

Open WebUI v0.6.6+ adds a branding condition. Keep Open WebUI branding visible unless the deployment qualifies for the documented exception or an applicable enterprise license permits changes. This integration does not rebrand or imply endorsement. Review the exact LICENSE and LICENSE_HISTORY for the selected release before distribution.

## Release gates

A green static test is not a successful deployment. The following remain unverified until run in the target environment: image provenance, bootstrap/admin setup, signup behavior, volume persistence, offline inference, network isolation, resource sizing, model quality, backup/restore, and the VX gateway audit path.

No production deployment, external exposure, write-capable tools, or canonical promotion is authorized by this change.

## Official references

- Open WebUI repository: https://github.com/open-webui/open-webui
- Open WebUI quick start: https://docs.openwebui.com/
- Environment configuration: https://docs.openwebui.com/reference/env-configuration/
- Hardening guide: https://docs.openwebui.com/getting-started/advanced-topics/hardening/
- License: https://docs.openwebui.com/license/
- Ollama: https://ollama.com/
