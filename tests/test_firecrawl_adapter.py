import unittest

from innovation_control.research_fabric import QueryPurpose, ResearchQuery
from tools.firecrawl_adapter import (
    SEARCH_URL,
    FirecrawlSearchProvider,
    UrllibFirecrawlTransport,
)


class FakeFirecrawlTransport:
    def __init__(self, response=None):
        self.calls = []
        self.response = response or {
            "success": True,
            "data": {
                "web": [
                    {
                        "url": "https://example.test/agent-memory",
                        "title": "Agent Memory Architecture",
                        "description": "A technical overview of persistent memory for agents.",
                        "publishedDate": "2026-12-01",
                    },
                    {
                        "url": "http://insecure.example.test/page",
                        "title": "Insecure result",
                        "description": "This result is excluded by the HTTPS-only source policy.",
                    },
                    {
                        "url": "https://example.test/empty",
                        "title": "Empty result",
                        "description": "",
                    },
                ]
            },
        }

    def post_json(self, url, payload, headers, timeout):
        self.calls.append((url, payload, dict(headers), timeout))
        return self.response


class FirecrawlAdapterTests(unittest.TestCase):
    def query(self, text="agent memory persistent"):
        return ResearchQuery("Q-agent-memory", text, QueryPurpose.DISCOVERY, True)

    def test_uses_bounded_v2_search_and_emits_secondary_snippet_evidence(self):
        transport = FakeFirecrawlTransport()
        provider = FirecrawlSearchProvider("firecrawl-test-key", transport=transport)
        records = provider.search(self.query(), ())
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].title, "Agent Memory Architecture")
        self.assertEqual(records[0].content, "A technical overview of persistent memory for agents.")
        self.assertEqual(records[0].evidence_class.value, "SECONDARY")
        self.assertEqual(records[0].metadata["read_only"], "true")
        self.assertEqual(records[0].metadata["snippet_only"], "true")
        self.assertEqual(records[0].metadata["auth_mode"], "api_key")
        self.assertEqual(transport.calls[0][0], SEARCH_URL)
        self.assertEqual(transport.calls[0][1]["sources"], [{"type": "web"}])
        self.assertEqual(transport.calls[0][1]["lane"], "instant")
        self.assertFalse(transport.calls[0][1]["domainTools"])
        self.assertNotIn("scrapeOptions", transport.calls[0][1])
        self.assertNotIn("crawl", transport.calls[0][1])
        self.assertEqual(transport.calls[0][2]["Authorization"], "Bearer firecrawl-test-key")

    def test_keyless_search_omits_authorization_header(self):
        transport = FakeFirecrawlTransport()
        provider = FirecrawlSearchProvider("", transport=transport)
        provider.search(self.query(), ())
        self.assertNotIn("Authorization", transport.calls[0][2])
        self.assertEqual(transport.calls[0][2]["User-Agent"], "VAIXLNS-Firecrawl-ReadOnly-Discovery/1.0")

    def test_caches_identical_queries_after_whitespace_normalization(self):
        transport = FakeFirecrawlTransport()
        provider = FirecrawlSearchProvider("key", transport=transport)
        provider.search(self.query("agent memory persistent"), ())
        provider.search(self.query("  AGENT   MEMORY persistent  "), ())
        self.assertEqual(len(transport.calls), 1)

    def test_respects_query_budget(self):
        transport = FakeFirecrawlTransport()
        provider = FirecrawlSearchProvider("key", transport=transport, max_queries=1)
        provider.search(self.query("first query"), ())
        with self.assertRaisesRegex(RuntimeError, "FIRECRAWL_QUERY_BUDGET_EXCEEDED"):
            provider.search(self.query("second query"), ())

    def test_bounds_result_count_and_timeout(self):
        transport = FakeFirecrawlTransport()
        with self.assertRaisesRegex(ValueError, "FIRECRAWL_MAX_RESULTS_OUT_OF_RANGE"):
            FirecrawlSearchProvider("key", transport=transport, max_results=11)
        with self.assertRaisesRegex(ValueError, "FIRECRAWL_TIMEOUT_OUT_OF_RANGE"):
            FirecrawlSearchProvider("key", transport=transport, timeout_seconds=31)

    def test_rejects_invalid_api_response(self):
        transport = FakeFirecrawlTransport({"success": True, "data": {"web": "not-an-array"}})
        provider = FirecrawlSearchProvider("key", transport=transport)
        with self.assertRaisesRegex(RuntimeError, "FIRECRAWL_WEB_RESULTS_INVALID"):
            provider.search(self.query(), ())

    def test_rejects_failed_api_response(self):
        transport = FakeFirecrawlTransport({"success": False, "error": "failed"})
        provider = FirecrawlSearchProvider("key", transport=transport)
        with self.assertRaisesRegex(RuntimeError, "FIRECRAWL_SEARCH_FAILED"):
            provider.search(self.query(), ())

    def test_transport_rejects_arbitrary_endpoints(self):
        transport = UrllibFirecrawlTransport()
        with self.assertRaisesRegex(PermissionError, "FIRECRAWL_ENDPOINT_DENIED"):
            transport.post_json("https://example.test/collect", {}, {}, 1)

    def test_empty_query_returns_without_network(self):
        transport = FakeFirecrawlTransport()
        provider = FirecrawlSearchProvider("key", transport=transport)
        self.assertEqual(provider.search(self.query("   "), ()), ())
        self.assertEqual(transport.calls, [])


if __name__ == "__main__":
    unittest.main()
