import os
import unittest
from unittest.mock import patch

from intelligence.openhands_agent_server_adapter import OpenHandsAgentServerAdapter


class FakeResponse:
    def __init__(self, body=b'{"status":"ok"}', status=200):
        self.body = body
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, _limit=-1):
        return self.body

    def getcode(self):
        return self.status


class FakeOpener:
    def __init__(self, responses=None, error=None):
        self.responses = list(responses or [])
        self.error = error
        self.requests = []

    def open(self, request, timeout):
        self.requests.append((request, timeout))
        if self.error:
            raise self.error
        return self.responses.pop(0)


class OpenHandsAdapterTests(unittest.TestCase):
    def test_missing_configuration_does_not_make_network_call(self):
        with patch.dict(os.environ, {}, clear=True):
            adapter = OpenHandsAgentServerAdapter(opener=FakeOpener())
        result = adapter.probe()
        self.assertEqual(result["status"], "not_configured")
        self.assertEqual(result["integration_lifecycle"], "DISCOVERED")

    def test_remote_plain_http_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "HTTPS_REQUIRED"):
            OpenHandsAgentServerAdapter(base_url="http://agent.example")

    def test_health_probe_is_read_only_and_redacts_auth(self):
        opener = FakeOpener([
            FakeResponse(b'{"status":"ok"}'),
            FakeResponse(b'{"version":"1.2.3","uptime":42,"secret":"never-return"}'),
        ])
        adapter = OpenHandsAgentServerAdapter(
            base_url="https://agent.example",
            session_api_key="test-secret",
            opener=opener,
        )
        result = adapter.probe()
        self.assertEqual(result["status"], "health_check_passed")
        self.assertEqual(result["server_info"], {"version": "1.2.3", "uptime": 42})
        self.assertNotIn("test-secret", str(result))
        self.assertNotIn("never-return", str(result))
        self.assertEqual([r[0].method for r in opener.requests], ["GET", "GET"])
        self.assertTrue(all(r[0].get_header("X-session-api-key") == "test-secret" for r in opener.requests))
        self.assertTrue(all(r[0].full_url.endswith(("/health", "/server_info")) for r in opener.requests))
        self.assertEqual(result["authority"], "none")
        self.assertEqual(result["integration_lifecycle"], "DISCOVERED")

    def test_connection_failure_is_safe(self):
        opener = FakeOpener(error=OSError("private endpoint and key"))
        adapter = OpenHandsAgentServerAdapter(
            base_url="https://agent.example", opener=opener
        )
        result = adapter.probe()
        self.assertEqual(result["status"], "unavailable")
        self.assertNotIn("private endpoint", str(result))

    def test_invalid_timeout_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "TIMEOUT_OUT_OF_RANGE"):
            OpenHandsAgentServerAdapter(timeout_seconds=0)


if __name__ == "__main__":
    unittest.main()
