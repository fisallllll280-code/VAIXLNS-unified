# Firecrawl read-only integration

## Purpose and authority boundary

This adapter adds Firecrawl web discovery to the existing VAIXLNS Research Decision Fabric. It is an evidence-acquisition source, not a verifier, policy engine, execution authority, or canonical-state writer.

The provider calls only `POST https://api.firecrawl.dev/v2/search`. It requests the `web` source type, uses the `instant` lane, and stores returned search-result snippets as `EvidenceClass.SECONDARY`. It does not call scrape, crawl, map, monitor, interact, or any website mutation endpoint.

A search snippet is a lead for evidence collection. It is not a full-page capture or a primary source. Any consequential claim must be checked against the linked page and classified separately before it can support an engineering decision.

## Scope and bounds

- Maximum 5 results per query by default; configurable up to 10.
- Maximum 12 distinct queries per provider instance.
- Default timeout: 15 seconds; hard range: 1–30 seconds.
- Maximum response size: 2 MiB.
- HTTPS result URLs only.
- Duplicate normalized queries are served from the in-memory cache during the run.
- API errors are fail-visible; the adapter does not retry blindly or hide rate limits.
- Raw search snippets are removed from the final research artifact by the existing report renderer; source URL, evidence class, revision, metadata and content digest remain.

The scope argument is intentionally not interpreted as a domain filter: current REDF scopes are repository identifiers, not trusted hostnames.

## Authentication

Set the optional GitHub Actions secret `FIRECRAWL_API_KEY` to use the authenticated Firecrawl account. The provider reads it from the environment and never prints or serializes it.

Firecrawl's current v2 documentation also describes keyless access for the search endpoint with limits. If the secret is absent, the adapter omits the Authorization header and marks the record's `auth_mode` as `keyless`; this mode is suitable for a bounded smoke run, not as a substitute for the authenticated account's quota.

Do not put the API key in source code, workflow inputs, committed files, artifacts, or chat.

## Workflow

Run **Firecrawl Read-only Discovery** manually from GitHub Actions. It runs the Firecrawl adapter's fake-transport unit tests, then invokes:

```bash
VX_RESEARCH_NETWORK_ENABLED=1 python scripts/run_global_research.py --execute --firecrawl \
  --mission "Discover and challenge evidence for VAIXLNS engineering innovations" \
  --repositories fisallllll280-code/VAIXLNS-unified \
  --output artifacts/firecrawl-readonly-research-report.json
```

The artifact is retained for 30 days. The report renderer excludes raw source bodies and marks the run as read-only, with canonical promotion disabled.

## Verification

The unit tests use a fake transport only. They validate endpoint confinement, keyless and keyed headers, bounded query/result counts, HTTPS-only source filtering, response schema checks, query caching, and snippet provenance. They do not prove that the user's live API key is configured or that a real Firecrawl request succeeded.

## Sources

- [Firecrawl API v2 introduction](https://docs.firecrawl.dev/api-reference/introduction)
- [Firecrawl v2 search endpoint](https://docs.firecrawl.dev/api-reference/endpoint/search)
- [Firecrawl rate limits](https://docs.firecrawl.dev/rate-limits)
