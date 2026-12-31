import json
import unittest

from website_intelligence.firecrawl_provider import (
    FirecrawlClient, FirecrawlConfig, FirecrawlError, HttpResult,
    validate_target_url,
)

PUBLIC_RESOLVER = lambda host, *args, **kwargs: [
    (None, None, None, None, ("93.184.216.34", 0))
]


class FakeTransport:
    def __init__(self, status=200, payload=None):
        self.status = status
        self.payload = payload if payload is not None else {"success": True, "data": []}
        self.calls = []

    def __call__(self, method, url, headers, body, timeout):
        self.calls.append((method, url, headers, body, timeout))
        return HttpResult(self.status, json.dumps(self.payload).encode())


class FirecrawlProviderTests(unittest.TestCase):
    def make_client(self, transport):
        return FirecrawlClient(
            FirecrawlConfig(api_key="test-secret-not-for-logs"),
            transport=transport, resolver=PUBLIC_RESOLVER,
        )

    def test_map_uses_v2_endpoint_and_bounded_same_site_scope(self):
        fake = FakeTransport()
        result = self.make_client(fake).map("https://example.com/", limit=25)
        method, url, headers, body, _ = fake.calls[0]
        self.assertTrue(result["success"])
        self.assertEqual(method, "POST")
        self.assertEqual(url, "https://api.firecrawl.dev/v2/map")
        self.assertEqual(headers["Authorization"], "Bearer test-secret-not-for-logs")
        self.assertEqual(json.loads(body), {
            "url": "https://example.com/", "limit": 25, "includeSubdomains": False,
        })

    def test_scrape_requests_html_and_markdown(self):
        fake = FakeTransport()
        self.make_client(fake).scrape("https://example.com/")
        payload = json.loads(fake.calls[0][3])
        self.assertEqual(payload["formats"], ["html", "markdown"])
        self.assertFalse(payload["onlyMainContent"])

    def test_crawl_is_bounded_and_disallows_external_links(self):
        fake = FakeTransport(payload={"success": True, "id": "crawl_123"})
        result = self.make_client(fake).start_crawl(
            "https://example.com/", max_pages=30, max_depth=2
        )
        payload = json.loads(fake.calls[0][3])
        self.assertEqual(result["id"], "crawl_123")
        self.assertEqual(payload["limit"], 30)
        self.assertEqual(payload["maxDepth"], 2)
        self.assertFalse(payload["allowExternalLinks"])
        self.assertFalse(payload["allowSubdomains"])

    def test_crawl_status_uses_get_and_validates_identifier(self):
        fake = FakeTransport()
        self.make_client(fake).crawl_status("crawl_123")
        self.assertEqual(fake.calls[0][0], "GET")
        with self.assertRaisesRegex(FirecrawlError, "CRAWL_ID_INVALID"):
            self.make_client(FakeTransport()).crawl_status("../other")

    def test_auth_failure_is_sanitized(self):
        client = self.make_client(FakeTransport(status=401, payload={"message": "secret"}))
        with self.assertRaises(FirecrawlError) as caught:
            client.map("https://example.com/")
        self.assertEqual(caught.exception.code, "PROVIDER_AUTHENTICATION_FAILED")
        self.assertNotIn("secret", str(caught.exception))

    def test_rate_limit_and_redirect_are_explicit(self):
        with self.assertRaisesRegex(FirecrawlError, "PROVIDER_RATE_LIMITED"):
            self.make_client(FakeTransport(status=429)).map("https://example.com/")
        with self.assertRaisesRegex(FirecrawlError, "PROVIDER_REDIRECT_REJECTED"):
            self.make_client(FakeTransport(status=302)).map("https://example.com/")

    def test_target_rejects_credentials_local_and_private_hosts(self):
        for url in (
            "https://user:pass@example.com/",
            "http://localhost/",
            "http://127.0.0.1/",
            "https://example.com:8443/",
        ):
            with self.assertRaises(FirecrawlError):
                validate_target_url(url, PUBLIC_RESOLVER)

    def test_target_rejects_dns_that_resolves_to_private_address(self):
        private_resolver = lambda *args, **kwargs: [
            (None, None, None, None, ("10.0.0.8", 0))
        ]
        with self.assertRaisesRegex(FirecrawlError, "TARGET_NON_PUBLIC_ADDRESS_FORBIDDEN"):
            validate_target_url("https://internal.example/", private_resolver)

    def test_limits_fail_closed(self):
        client = self.make_client(FakeTransport())
        with self.assertRaisesRegex(FirecrawlError, "MAP_LIMIT_OUT_OF_RANGE"):
            client.map("https://example.com/", limit=99999)
        with self.assertRaisesRegex(FirecrawlError, "MAX_DEPTH_OUT_OF_RANGE"):
            client.start_crawl("https://example.com/", max_depth=99)

    def test_missing_api_key_is_rejected(self):
        with self.assertRaisesRegex(FirecrawlError, "FIRECRAWL_API_KEY_MISSING_OR_INVALID"):
            FirecrawlConfig.from_env({})


if __name__ == "__main__":
    unittest.main()
