import unittest

from innovation_control.research_fabric import QueryPurpose, ResearchQuery
from tools.product_hunt_adapter import (
    GRAPHQL_URL, TOKEN_URL, ProductHuntSearchProvider,
)


class FakeProductHuntTransport:
    def __init__(self):
        self.calls = []

    def post_json(self, url, payload, headers, timeout):
        self.calls.append((url, payload, dict(headers), timeout))
        if url == TOKEN_URL:
            return {"access_token": "fake-token", "scope": "public"}
        if url == GRAPHQL_URL:
            return {"data": {"posts": {
                "edges": [
                    {"node": {"id": 1, "name": "Agent Memory", "tagline": "Persistent memory for AI agents",
                              "url": "https://www.producthunt.com/products/agent-memory",
                              "website": "https://example.test", "createdAt": "2026-01-01T00:00:00Z"}},
                    {"node": {"id": 2, "name": "Other App", "tagline": "A calendar utility",
                              "url": "https://www.producthunt.com/products/other-app",
                              "website": "https://example.test", "createdAt": "2026-01-02T00:00:00Z"}},
                ],
                "pageInfo": {"hasNextPage": False, "endCursor": None},
            }}}
        raise AssertionError("Unexpected endpoint")


class ProductHuntAdapterTests(unittest.TestCase):
    def query(self):
        return ResearchQuery("Q-agent-memory", "agent memory persistent", QueryPurpose.DISCOVERY, True)

    def test_uses_public_client_credentials_and_graphql_read_only_query(self):
        transport = FakeProductHuntTransport()
        provider = ProductHuntSearchProvider("client-id", "client-secret", transport=transport)
        records = provider.search(self.query(), ())
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].title, "Agent Memory")
        self.assertEqual(records[0].metadata["read_only"], "true")
        self.assertEqual(records[0].metadata["product_hunt_post_id"], "1")
        self.assertEqual(transport.calls[0][0], TOKEN_URL)
        self.assertEqual(transport.calls[0][1]["grant_type"], "client_credentials")
        self.assertEqual(transport.calls[1][0], GRAPHQL_URL)
        self.assertEqual(transport.calls[1][2]["Authorization"], "Bearer fake-token")
        self.assertNotIn("mutation", transport.calls[1][1]["query"].casefold())

    def test_caches_posts_and_access_token_between_search_lanes(self):
        transport = FakeProductHuntTransport()
        provider = ProductHuntSearchProvider("client-id", "client-secret", transport=transport)
        provider.search(self.query(), ())
        provider.search(self.query(), ())
        self.assertEqual(len(transport.calls), 2)

    def test_rejects_non_public_scope(self):
        transport = FakeProductHuntTransport()
        transport.post_json = lambda *args, **kwargs: {"access_token": "x", "scope": "public write"}
        provider = ProductHuntSearchProvider("client-id", "client-secret", transport=transport)
        with self.assertRaisesRegex(PermissionError, "PRODUCT_HUNT_SCOPE_MUST_BE_PUBLIC_ONLY"):
            provider.search(self.query(), ())

    def test_rejects_missing_oauth_scope(self):
        transport = FakeProductHuntTransport()
        transport.post_json = lambda *args, **kwargs: {"access_token": "x"}
        provider = ProductHuntSearchProvider("client-id", "client-secret", transport=transport)
        with self.assertRaisesRegex(PermissionError, "PRODUCT_HUNT_SCOPE_MUST_BE_PUBLIC_ONLY"):
            provider.search(self.query(), ())

    def test_requires_credentials(self):
        with self.assertRaisesRegex(ValueError, "PRODUCT_HUNT_CLIENT_CREDENTIALS_REQUIRED"):
            ProductHuntSearchProvider("", "", transport=FakeProductHuntTransport())

    def test_bounds_page_size_and_pages(self):
        with self.assertRaisesRegex(ValueError, "PRODUCT_HUNT_PAGE_SIZE_OUT_OF_RANGE"):
            ProductHuntSearchProvider("id", "secret", page_size=26, transport=FakeProductHuntTransport())
        with self.assertRaisesRegex(ValueError, "PRODUCT_HUNT_MAX_PAGES_OUT_OF_RANGE"):
            ProductHuntSearchProvider("id", "secret", max_pages=4, transport=FakeProductHuntTransport())


if __name__ == "__main__":
    unittest.main()
