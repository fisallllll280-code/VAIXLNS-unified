import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.server import create_app


ROOT = Path(__file__).resolve().parents[1]
EXPECTED = {"github", "vercel", "floot", "booking-com", "gmail", "notion", "tinyfish", "product-hunt"}


class UnifiedServiceApiTests(unittest.TestCase):
    def test_inventory_exposes_requested_services_without_false_live_claims(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {"VAIXLNS_AGENT_RUNTIME_ENABLED": "false"}, clear=False):
                app = create_app(db_path=Path(temp) / "events.db", workspace_root=ROOT)
                with TestClient(app) as client:
                    response = client.get("/integrations/services")
                    self.assertEqual(response.status_code, 200)
                    payload = response.json()
                    providers = {item["id"]: item for item in payload["providers"]}
                    self.assertTrue(EXPECTED <= providers.keys())
                    self.assertEqual(payload["policy"]["default"], "deny")
                    self.assertFalse(payload["policy"]["writes_enabled"])
                    for provider_id in EXPECTED:
                        provider = providers[provider_id]
                        self.assertEqual(provider["lifecycle_state"], "DISCOVERED")
                        self.assertFalse(provider["verified"])
                        self.assertNotEqual(provider["runtime_state"], "verified")

    def test_provider_detail_and_unknown_provider(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {"VAIXLNS_AGENT_RUNTIME_ENABLED": "false"}, clear=False):
                app = create_app(db_path=Path(temp) / "events.db", workspace_root=ROOT)
                with TestClient(app) as client:
                    detail = client.get("/integrations/services/github")
                    self.assertEqual(detail.status_code, 200)
                    self.assertEqual(detail.json()["provider"]["id"], "github")
                    missing = client.get("/integrations/services/not-a-provider")
                    self.assertEqual(missing.status_code, 404)

    def test_service_hub_page_is_served(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {"VAIXLNS_AGENT_RUNTIME_ENABLED": "false"}, clear=False):
                app = create_app(db_path=Path(temp) / "events.db", workspace_root=ROOT)
                with TestClient(app) as client:
                    response = client.get("/services")
                    self.assertEqual(response.status_code, 200)
                    self.assertIn("مركز الخدمات الموحد", response.text)


if __name__ == "__main__":
    unittest.main()
