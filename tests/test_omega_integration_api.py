import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from api.server import create_app


class OmegaIntegrationApiTests(unittest.TestCase):
    def test_status_is_authenticated_and_read_only(self):
        import os
        previous = os.environ.get("VAIXLNS_API_TOKEN")
        os.environ["VAIXLNS_API_TOKEN"] = "omega-test-secret"
        try:
            with TemporaryDirectory() as directory:
                with TestClient(create_app(Path(directory) / "omega.db", workspace_root=directory)) as client:
                    denied = client.get("/workspace/integration-studio/status")
                    self.assertEqual(denied.status_code, 401)
                    response = client.get(
                        "/workspace/integration-studio/status",
                        headers={"Authorization": "Bearer omega-test-secret"},
                    )
                    self.assertEqual(response.status_code, 200, response.text)
                    data = response.json()
                    self.assertEqual(data["execution_mode"], "plan-only")
                    self.assertEqual(data["approval_policy"], "each")
                    self.assertTrue(data["api"]["read_only"])
                    self.assertFalse(data["api"]["provider_calls_performed"])
                    self.assertFalse(data["api"]["remote_writes_performed"])
                    self.assertEqual(data["api"]["execution_authority"], "none")
                    self.assertNotIn("omega-test-secret", response.text)
        finally:
            if previous is None:
                os.environ.pop("VAIXLNS_API_TOKEN", None)
            else:
                os.environ["VAIXLNS_API_TOKEN"] = previous


if __name__ == "__main__":
    unittest.main()
