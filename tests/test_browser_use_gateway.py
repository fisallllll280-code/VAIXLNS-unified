import os
import tempfile
import unittest
from unittest.mock import patch

from integrations.browser_use.gateway import BrowserUseError, BrowserUseGateway, validate_domains


class BrowserUseGatewayTests(unittest.TestCase):
    def test_rejects_empty_or_wildcard_domain(self):
        with self.assertRaises(BrowserUseError):
            validate_domains([])
        with self.assertRaises(BrowserUseError):
            validate_domains(["*.example.com"])

    def test_normalizes_and_deduplicates_domains(self):
        self.assertEqual(validate_domains(["Example.com", "example.com"]), ["example.com"])

    def test_default_denies_execution_without_worker(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {}, clear=True):
            gateway = BrowserUseGateway(f"{tmp}/browser.db")
            self.assertEqual(gateway.status()["state"], "BLOCKED_SANDBOX_REQUIRED")
            with self.assertRaisesRegex(BrowserUseError, "BROWSER_WORKER_NOT_CONFIGURED"):
                gateway.submit("Find public information", ["example.com"])

    def test_rejects_non_loopback_http_worker(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
            "VAIXLNS_BROWSER_WORKER_URL": "http://worker.example.com",
            "VAIXLNS_BROWSER_WORKER_TOKEN": "test-token",
        }, clear=True):
            gateway = BrowserUseGateway(f"{tmp}/browser.db")
            with self.assertRaisesRegex(BrowserUseError, "WORKER_URL_MUST_USE_HTTPS"):
                gateway.status()

    def test_rejects_invalid_step_budget(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
            "VAIXLNS_BROWSER_WORKER_URL": "http://127.0.0.1:8001",
            "VAIXLNS_BROWSER_WORKER_TOKEN": "test-token",
        }, clear=True):
            gateway = BrowserUseGateway(f"{tmp}/browser.db")
            with self.assertRaisesRegex(BrowserUseError, "MAX_STEPS_MUST_BE"):
                gateway.submit("Find public information", ["example.com"], 13)


if __name__ == "__main__":
    unittest.main()
