# VAIXLNS Universal AI Connectivity V1

**Contract:** VAIXLNS-AI-CONNECTIVITY-001  
**Status:** PROPOSED / SANDBOX FOUNDATION — NOT RUNTIME VERIFIED  
**Branch:** feat/universal-ai-connectivity-foundation

## Objective

Provide one governed entry point for multiple AI model providers while avoiding repeated manual API-key handling. VAIXLNS owns routing policy, identity boundaries, audit evidence, capability matching, and provider admission. Providers remain replaceable adapters.

This is not a promise that every provider supports passwordless or federated authentication. A provider is credentialless only when its official API supports a supported identity flow, or when inference runs locally inside an explicitly trusted boundary.

## Existing foundation discovered in this repository

- `integrations/connector_runtime/`: immutable connector registry and fail-closed read-only HTTP adapter.
- `core/identity.py`: local actor and session primitives.
- `intelligence/model_registry.py`: provider-neutral model capability registry.
- `adapters/github_federation.py`: GitHub federation adapter.
- Existing connector and federation tests.

V1 extends these foundations; it must not create a competing identity system or silently replace canonical artifacts.

## Target request path

```text
VAIXLNS Client
  -> Policy / Authority Gate
  -> AI Gateway
  -> Capability & Model Router
  -> Identity Broker
  -> Provider Adapter
  -> Provider API or Local Runtime
  -> Response Normalizer
  -> Evidence / Event Ledger
  -> VAIXLNS Client
```

## Authentication profiles

1. **Workload Identity Federation (preferred):** workload obtains a short-lived OIDC/SPIFFE identity from its hosting platform and exchanges it with a provider that explicitly supports federation.
2. **Cloud workload identity / ADC:** use the cloud platform's attached identity and IAM permissions where supported.
3. **OAuth delegated user consent:** only for provider APIs that explicitly document the relevant OAuth flow and scopes. Store refresh credentials only in an approved encrypted secret manager when unavoidable; never in source code or ordinary logs.
4. **Local inference:** no external provider credential; network access and model execution remain constrained by local policy.
5. **API-key-only provider:** not eligible for credentialless-only mode. It remains disabled until an administrator explicitly provisions a provider credential into an approved secret manager. VAIXLNS must not ask the end user to paste keys into chat or commit them.

## Provider evidence snapshot

The companion manifest records documented profiles for OpenAI API workload identity federation, Anthropic workload identity federation, Google Cloud workload identity / ADC, Vercel AI Gateway workload identity federation (limited beta), and local inference.

A documented profile is not an active connection. Each provider remains `sandbox_only` until tenant setup, permission mapping, token exchange, model access, request/response conformance, revocation, and audit tests pass.

## Identity and authority invariants

- Human identity, workload identity, provider principal, and delegated user identity are distinct.
- Authentication does not grant authorization; every action is checked by VAIXLNS policy.
- Provider credentials never enter prompts, model context, event payloads, logs, or repository files.
- Short-lived access tokens exist only in process memory and are redacted from diagnostics.
- No browser cookies, ChatGPT session tokens, or subscription credentials are extracted or reused.
- No provider billing, plan limits, consent screens, or access controls are bypassed.
- Unknown providers and unsupported auth modes fail closed.
- Automatic fallback is disabled until capability, data-handling, region, cost, and policy compatibility are verified.
- Revocation and token-expiry failures stop requests; they do not silently downgrade to a less secure credential mode.

## Admission state machine

`DISCOVERED -> DOCS_VERIFIED -> AUTH_PROFILE_VERIFIED -> TENANT_CONFIGURED -> SANDBOXED -> CONTRACT_TESTED -> SECURITY_REVIEWED -> ENABLED`

Promotion requires evidence for:
- issuer and audience validation;
- subject/claim mapping and least-privilege scopes;
- token expiry and renewal;
- revocation and denial behavior;
- provider model availability and capability declaration;
- request/response schema compatibility;
- timeout, rate-limit, retry, and error-redaction behavior;
- audit record completeness without secret leakage.

## V1 implementation sequence

1. Validate the provider manifest and keep every provider disabled.
2. Add a provider-neutral identity-broker interface to the existing runtime.
3. Implement OIDC token exchange adapters for supported providers, beginning with OpenAI and Anthropic.
4. Add cloud identity support for Google Cloud deployments.
5. Evaluate Vercel AI Gateway WIF separately because its published availability is limited beta.
6. Add capability-aware routing and response normalization.
7. Add deterministic tests using mocked issuer/provider endpoints.
8. Run sandbox integration tests only after tenant administrators configure federation.

## Local user interface admission — Open WebUI

Open WebUI is admitted as a replaceable self-hosted interface, not as a model provider, identity authority, policy engine, or canonical data store. The sandbox deployment contract is maintained in `config/open_webui_local_ai_fabric.v1.json` and `docs/OPEN_WEBUI_LOCAL_AI_FABRIC_V1.md`.

The initial Compose profile connects Open WebUI directly to Ollama for local experimentation. This direct path bypasses the VAIXLNS policy gateway and AI request audit ledger, so it is restricted to synthetic/non-sensitive data and sandbox use. Production admission remains blocked until Open WebUI is connected to an OpenAI-compatible VX gateway that enforces caller authentication, model capability policy, redaction, request auditing, and fail-closed routing.

## Explicit non-goals

- No universal OAuth login that magically authorizes every provider.
- No use of a ChatGPT subscription as a substitute for API access.
- No credential scraping from browsers, desktop applications, or local files.
- No automatic creation of paid provider accounts or billing resources.
- No production enablement, deployment, or write-capable provider tools in this foundation.

## Official references

- OpenAI: https://developers.openai.com/api/docs/guides/workload-identity-federation
- Anthropic: https://platform.claude.com/docs/en/manage-claude/workload-identity-federation
- Google Cloud: https://cloud.google.com/iam/docs/workload-identity-federation
- Google Cloud ADC: https://cloud.google.com/docs/authentication/application-default-credentials
- Vercel AI Gateway: https://vercel.com/docs/ai-gateway/authentication-and-byok/workload-identity
