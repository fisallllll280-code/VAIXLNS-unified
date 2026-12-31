# VAIXLNS Firecrawl Provider V1

**State:** IMPLEMENTED adapter contract + deterministic unit tests; live credentials and runtime connectivity remain environment-dependent.  
**Semantic contract:** \`language/examples/firecrawl_provider.vxsl\`  
**Execution adapter:** \`website_intelligence/firecrawl_provider.py\`

## Role in the unified platform

Firecrawl is the remote discovery and extraction provider. VAIXLNS remains the authority for identity, authorization, project state, evidence, and promotion.

\`\`\`text
VAIXLNS Intent
  → Policy / Scope Gate
  → Firecrawl map (discover URLs)
  → Firecrawl scrape / bounded crawl
  → VAIXLNS Website Intelligence (local snapshot + asset archive)
  → Manifest + SHA-256 + ZIP
  → VX verification / evidence ledger
  → Review / approval
\`\`\`

The existing native capture engine remains the offline archive authority. Firecrawl output is input evidence, not canonical state. The adapter does not publish or deploy snapshots.

## Implemented API surface

- \`map(url, limit)\` — URL discovery; subdomains excluded by default.
- \`scrape(url)\` — HTML and Markdown extraction.
- \`start_crawl(url, max_pages, max_depth)\` — bounded crawl; external links and subdomains disabled.
- \`crawl_status(crawl_id)\` — read-only job status.

The client uses the Firecrawl v2 HTTPS API, a fixed provider origin, a server-side bearer secret, bounded response size and timeout, and sanitized provider errors. It does not retry POST operations automatically, avoiding duplicate jobs. Authentication failures, permission denial, rate limits, redirects, malformed JSON and transport errors remain distinct outcomes.

## Runtime configuration

Set \`FIRECRAWL_API_KEY\` in the deployment secret manager or protected runtime environment. Never commit it, place it in a browser bundle, return it from a status endpoint, or include it in logs/events. The adapter does not accept a key in user task arguments.

## Safety boundary

- Only HTTP/HTTPS public targets; no embedded target credentials, localhost, private/reserved IPs, or non-standard ports.
- Same-origin and bounded crawl by default; no subdomain or external-link traversal.
- Read-only discovery/extraction only. No forms, login automation, protected API access, or site mutation.
- Firecrawl crawl is not the offline-copy engine. The native VAIXLNS capture stage is responsible for asset collection, URL rewriting, archive integrity and limitations reporting.
- Capture only public content or sites the workspace owner is authorized to archive. Respect robots, rate limits, copyright and source licenses.

## Verification

Run:

\`\`\`bash
python -m unittest tests.test_firecrawl_provider -v
python -m unittest tests.test_website_intelligence_capture -v
\`\`\`

Tests use an injected fake transport and fake public DNS resolver; they do not call Firecrawl or crawl external sites. A successful unit test is not live-provider connectivity evidence.

## Open acceptance gates

1. Configure a scoped Firecrawl API credential in the target runtime.
2. Run an approved read-only smoke test against a user-owned or explicitly authorized site.
3. Persist provider job IDs and normalized results in the append-only VX ledger without storing secrets.
4. Feed mapped URLs into the native snapshot engine and verify every local reference and archive digest.
5. Exercise timeout, quota, cancellation, restart/resume and partial-result behavior.
6. Connect the provider status to the existing VAIXLNS console and show CONFIGURED / CONNECTED / OPERATIONAL / VERIFIED separately.

No production deployment, external publishing or canonical promotion is performed by this adapter.
