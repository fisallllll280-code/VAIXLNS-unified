# VAIXLNS OpenAI Responses Adapter V1

**Status:** IMPLEMENTED CANDIDATE — MOCK TESTS ADDED, NOT YET EXECUTED  
**Provider:** `openai-api`  
**API surface:** Responses API

## Runtime contract

`OpenAIResponsesAdapter` accepts a host-owned `TokenProvider`. The provider returns a short-lived OpenAI API bearer token for each request. The adapter creates a request-scoped official OpenAI Python SDK client, calls `responses.create`, and returns a small normalized result containing provider, model, output text, and request ID.

The adapter does not read credentials from environment variables, prompts, repository files, browser sessions, or ChatGPT cookies. It does not implement a speculative token exchange. A deployment must supply a token provider backed by an administrator-configured OpenAI Workload Identity Federation profile (or another explicitly approved credential source).

## Request path

```text
VAIXLNS policy/authority gate
  -> OpenAIResponsesAdapter
  -> TokenProvider (host identity broker)
  -> short-lived bearer token
  -> official OpenAI SDK
  -> Responses API
  -> normalized result
  -> VAIXLNS caller / evidence ledger
```

## Security and failure behavior

- No token provider or empty token: fail closed with `IDENTITY_TOKEN_UNAVAILABLE`.
- Provider and identity exceptions are redacted; exception text is never returned.
- No automatic retry in the SDK (`max_retries=0`); retry policy remains owned by VAIXLNS orchestration.
- Bounded request timeout; input and model identifiers are validated.
- No provider fallback, billing setup, live calls, or automatic enablement.
- The token provider owns issuer/audience/subject validation, token freshness, renewal, and revocation handling.

## WIF deployment prerequisite

An OpenAI Platform administrator must configure a trusted identity provider and map the workload identity to a Platform service account. Token exchange does not create the service account, project, or permissions. Until that setup and its claims are verified, the adapter remains a mock-tested candidate and is not an active connection.

Official references:
- [OpenAI TypeScript/JavaScript SDK and API library reference](https://developers.openai.com/api/reference/typescript)
- [OpenAI Workload Identity Federation](https://developers.openai.com/api/docs/guides/workload-identity-federation)
- [OpenAI API overview and authentication](https://developers.openai.com/api/reference/overview)

## Validation

Run from the repository root:

```bash
python -m pytest -q tests/test_openai_responses_adapter.py
```

Passing mock tests proves adapter contract behavior only. It does not prove live OpenAI authentication, model entitlement, billing availability, WIF tenant configuration, or production readiness.
