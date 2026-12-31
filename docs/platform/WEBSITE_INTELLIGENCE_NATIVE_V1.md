# VAIXLNS Website Intelligence — Native Capture v1

**Implementation state:** initial bounded execution adapter; not production-certified.  
**Semantic source:** language/examples/website_intelligence.vxsl  
**Execution adapter:** website_intelligence/capture.py

## Implemented in this slice

- Explicit authorization gate before capture.
- HTTP/HTTPS only; rejects URL credentials, localhost, private/non-global IP addresses and non-standard ports.
- No redirect following, preventing redirect-based scope escape.
- Same-origin capture by default; additional origins require explicit policy entries.
- Bounded page count, resource count, per-resource bytes, total bytes and timeout.
- Robots policy enabled by default; unavailable robots policy fails closed.
- HTML page and static asset collection, local path rewriting, manifest with content digest, and ZIP export.
- Stable capture identity derived from the normalized source URL.

## Deliberate limits

This first slice does not execute JavaScript, emulate user interactions, reproduce server-side APIs/databases, copy authentication sessions, or bypass bot controls/paywalls. Dynamic-site rendering is a separate sandboxed capability and must be approved and tested independently. The snapshot is a static archive, not a deployable copy of the source backend.

## Invocation from the adapter layer

    from website_intelligence.capture import CapturePolicy, WebsiteIntelligence

    policy = CapturePolicy(authorized=True, max_pages=40, respect_robots=True)
    report = WebsiteIntelligence(policy).capture(
        "https://example.com/", "./artifacts/example-snapshot"
    )
    print(report.to_dict())

## Lifecycle and evidence

DISCOVERED → AUTHORIZED → CAPTURING → SNAPSHOTTED → VERIFIED  
A capture with blocked or failed resources is PARTIAL, never silently promoted. Preserve the manifest, archive digest, skipped-resource reasons and the policy used. No public deployment or canonical promotion is performed by this module.

## Verification

    python -m unittest tests.test_website_intelligence_capture -v

All tests use a deterministic fake transport; they do not crawl external websites.
