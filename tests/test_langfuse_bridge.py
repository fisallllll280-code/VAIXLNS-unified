import unittest

from telemetry.langfuse_bridge import (
    LangfuseConfigurationError,
    load_langfuse_config,
)


class LangfuseBridgeTests(unittest.TestCase):
    def test_disabled_by_default(self):
        self.assertIsNone(load_langfuse_config({}))

    def test_missing_credentials_rejected_when_enabled(self):
        with self.assertRaisesRegex(LangfuseConfigurationError, "CREDENTIALS_REQUIRED"):
            load_langfuse_config({"VX_LANGFUSE_ENABLED": "true"})

    def test_remote_http_rejected(self):
        env = {
            "VX_LANGFUSE_ENABLED": "true",
            "LANGFUSE_PUBLIC_KEY": "public",
            "LANGFUSE_SECRET_KEY": "secret",
            "LANGFUSE_BASE_URL": "http://example.com",
        }
        with self.assertRaisesRegex(LangfuseConfigurationError, "HTTPS_REQUIRED"):
            load_langfuse_config(env)

    def test_url_userinfo_query_and_fragment_rejected(self):
        for url in (
            "https://user:pass@example.com",
            "https://example.com?token=x",
            "https://example.com/#fragment",
        ):
            env = {
                "VX_LANGFUSE_ENABLED": "true",
                "LANGFUSE_PUBLIC_KEY": "public",
                "LANGFUSE_SECRET_KEY": "secret",
                "LANGFUSE_BASE_URL": url,
            }
            with self.subTest(url=url), self.assertRaises(LangfuseConfigurationError):
                load_langfuse_config(env)

    def test_endpoint_and_headers_are_built_without_exposing_secret_in_repr(self):
        env = {
            "VX_LANGFUSE_ENABLED": "true",
            "LANGFUSE_PUBLIC_KEY": "project-123",
            "LANGFUSE_SECRET_KEY": "do-not-print-this",
            "LANGFUSE_BASE_URL": "https://cloud.langfuse.com",
        }
        config = load_langfuse_config(env)
        self.assertEqual(config.endpoint, "https://cloud.langfuse.com/api/public/otel/v1/traces")
        self.assertEqual(config.headers["langfuse-project-id"], "project-123")
        self.assertNotIn("do-not-print-this", repr(config))

    def test_loopback_http_is_allowed_for_local_self_host(self):
        env = {
            "VX_LANGFUSE_ENABLED": "true",
            "LANGFUSE_PUBLIC_KEY": "public",
            "LANGFUSE_SECRET_KEY": "secret",
            "LANGFUSE_BASE_URL": "http://127.0.0.1:3000",
        }
        config = load_langfuse_config(env)
        self.assertTrue(config.endpoint.startswith("http://127.0.0.1:3000/"))


if __name__ == "__main__":
    unittest.main()
