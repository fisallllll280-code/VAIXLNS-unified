# VAIXLNS Integration Assessment — TokenRouter & Heretic
**Record:** VAIXLNS-RESEARCH-TR-HE-001  
**Status:** RESEARCHED / NOT INTEGRATED / NOT VERIFIED  
**Target:** `VAIXLNS-unified`  
**Branch:** `research/tokenrouter-heretic-assessment-001`  
**Assessment date:** 2027-01-02

## Executive decision

| Candidate | Decision | Reason |
|---|---|---|
| TokenRouter | **CONDITIONAL CANDIDATE** | Official catalog currently lists Moonshot Kimi K3 as a paid OpenAI-compatible model. The advertised 50-million-token free promotion and the exact `moonshotai/kimi-k3-free` identifier were not corroborated by the official catalog/pricing evidence reviewed. |
| Heretic | **DO NOT ADOPT AS A RUNTIME DEPENDENCY** | The upstream `p-e-w/heretic` repository is archived (read-only) as of 2026-11-28. Its advertised default behavior includes suppression/removal of refusal behavior. VAIXLNS should not operationalize removal of safety safeguards. |

No API keys were supplied or tested. No provider account was created. No model inference request was sent. No model weights were modified. This record is a source-based assessment, not a live integration certification.

## 1. TokenRouter

### Verified from public provider material

- TokenRouter advertises a free plan. Its pricing page currently describes a limit of **1,000 gateway requests/month** and access to **2 of 13 providers** on the free tier; this is not an unlimited-use entitlement.
- The current model catalog lists `moonshotai/kimi-k3` as a Moonshot text model with OpenAI-compatible API format.
- The catalog lists Kimi K3 pricing at **$1.80 / 1M input tokens** and **$9.00 / 1M output tokens** in the displayed discounted prices. Therefore the model listing does not substantiate the claim that Kimi K3 itself is free.
- The exact promotional identifier `moonshotai/kimi-k3-free` and the 50-million-token allowance were not found in the official catalog evidence reviewed. Treat both as **UNVERIFIED**, not as an entitlement.
- TokenRouter's terms describe dynamic usage limits and concurrency controls. API keys may expire and have a maximum validity period of 30 days under the current terms.
- Its privacy policy says prompts/responses are not stored by default, subject to stated exceptions; requests routed to external model providers may be processed under those providers' own policies. This is not a blanket guarantee that every upstream route has identical retention or training terms.

### VAIXLNS fit

**Architecture fit: GOOD, subject to a provider-neutral adapter.**

Recommended boundary:
- Add TokenRouter as an optional provider adapter behind the existing model/provider routing boundary; do not make it a privileged runtime or governance authority.
- Keep API credentials in deployment secrets only. Never commit keys, place them in frontend code, or write them to the event ledger.
- Record provider/model identifier, request metadata, token usage, latency, outcome, and a redacted evidence reference. Do not persist raw prompts/responses by default.
- Add explicit budget ceilings, request/concurrency limits, timeouts, bounded retries, and a provider kill switch.
- Route only approved, non-sensitive test prompts until privacy, data residency, upstream routing, and contractual terms are reviewed.
- Treat model availability and pricing as dynamic provider data, not hard-coded canonical facts.

### Acceptance gates before enabling

1. Official account-side confirmation of any promotional credit, its expiry, eligible model IDs, and usage restrictions.
2. Verify the actual model ID through the provider's authenticated model catalogue; do not assume the social-post ID is valid.
3. Contract tests for OpenAI-compatible request/response shape, streaming, errors, timeouts, and usage reporting.
4. Verify budget enforcement and secret redaction.
5. Review the applicable privacy terms for the selected upstream route.
6. Run a small, non-sensitive evaluation set and record reproducible results.

**Current state:** RESEARCHED. Adapter implementation and live provider verification are NOT DONE.

## 2. Heretic

### Verified from upstream repository

- The original `p-e-w/heretic` repository is archived and read-only as of 2026-11-28.
- Its README describes training-free model modification using optimization and weight-space modifiers, including refusal suppression/abliteration and other behavioral changes.
- The repository is licensed AGPL-3.0-or-later; any future code reuse or distribution requires a separate license review.
- The upstream README discusses reproducibility, but reproducibility of a modified artifact does not establish behavioral safety, factual quality, or fitness for a VAIXLNS use case.

### VAIXLNS fit and safety boundary

**Runtime adoption: REJECTED for now.**

VAIXLNS will not integrate or automate a workflow whose objective is to remove safety refusal safeguards. Such a change could cause the model to comply with harmful requests and would weaken the governed execution boundary.

Safe research scope, if reconsidered:
- Read-only study of the algorithm and its evaluation methodology.
- Evaluate benign qualities such as verbosity, consistency, and sycophancy without suppressing safety refusals.
- Compare any research model against its unmodified baseline using the same fixed test set.
- Include safety regression tests, harmful-request refusal checks, factuality checks, capability regression checks, and provenance of the source weights.
- Keep any experimental model isolated from production tools, secrets, external actions, and canonical model routing.
- Require human review and an explicit model-artifact promotion decision.

Because the upstream repository is archived, maintenance continuity and dependency security would also need a separate assessment. No installation, weight-editing, or refusal-removal procedure is part of this integration record.

## 3. Comparative readiness

| Dimension | TokenRouter | Heretic |
|---|---|---|
| Upstream availability | Public service; current catalog visible | Original repo archived |
| Interface | OpenAI-compatible API listed for Kimi K3 | Local model transformation tool |
| Free claim | 50M-token claim unverified; K3 listing is priced | Not applicable |
| Privacy / security | Requires route-specific review and secret controls | Requires isolated research and model provenance |
| VAIXLNS integration | Provider adapter candidate | Research-only, no runtime adoption |
| Implementation in this branch | Not implemented | Not implemented |
| Verification | Public-source review only | Public-source review only |

## 4. Evidence and references

- TokenRouter pricing: https://www.tokenrouter.io/pricing
- TokenRouter model catalogue: https://www.tokenrouter.com/models/
- Kimi K3 model listing: https://www.tokenrouter.com/models/moonshotai/kimi-k3/
- TokenRouter terms: https://www.tokenrouter.com/docs/terms-of-use/
- TokenRouter privacy policy: https://www.tokenrouter.com/docs/privacy-policy/
- TokenRouter rate limits: https://www.tokenrouter.com/docs/rate-limits-concurrency/
- Heretic upstream repository: https://github.com/p-e-w/heretic

## 5. Final status

- TokenRouter: **CONDITIONAL / NOT IMPLEMENTED / NOT LIVE-TESTED**.
- Heretic: **RESEARCH-ONLY / RUNTIME ADOPTION REJECTED**.
- Main branch: **UNCHANGED**.
- Pull request: **NOT OPENED**.
- Merge or deployment: **NOT PERFORMED**.
- Credentials: **NONE REQUESTED OR STORED**.

Promotion requires the acceptance gates above and evidence attached to a later change proposal. This report does not grant either provider or model execution authority.
