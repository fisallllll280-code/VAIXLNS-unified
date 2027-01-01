import json
import os
from pathlib import Path
import tempfile
import unittest

from fastapi.testclient import TestClient

from api.server import create_app
from tools.tool_library import ToolLibrary


ROOT = Path(__file__).resolve().parents[1]


class ToolLibraryTests(unittest.TestCase):
    def test_catalog_includes_repository_inventory_and_local_tools(self):
        library = ToolLibrary(ROOT)
        inventory = json.loads((ROOT / "inventory" / "github-repositories.json").read_text(encoding="utf-8"))
        catalog = library.list(limit=5000)
        self.assertGreaterEqual(catalog["summary"]["discovered"], len(inventory["repositories"]))
        self.assertGreaterEqual(catalog["summary"]["admitted_local"], 4)
        self.assertIn("repo.search", {row["id"] for row in catalog["tools"]})

    def test_discovery_never_makes_repository_runnable(self):
        library = ToolLibrary(ROOT)
        row = next(row for row in library.list(limit=5000)["tools"]
                   if row["source_kind"] == "github_repository")
        self.assertFalse(row["runnable"])
        self.assertEqual(row["lifecycle_state"], "DISCOVERED")
        with self.assertRaises(PermissionError):
            library.execute(row["id"], {})

    def test_provider_capability_is_not_promoted_to_runnable(self):
        library = ToolLibrary(ROOT)
        row = next(row for row in library.list(limit=5000)["tools"]
                   if row["source_kind"] == "provider_capability")
        self.assertFalse(row["runnable"])
        self.assertTrue(row["approval_required"])

    def test_platform_capabilities_are_indexed_without_admission(self):
        library = ToolLibrary(ROOT)
        rows = [row for row in library.list(limit=5000)["tools"]
                if row["source_kind"] == "platform_capability"]
        self.assertTrue(rows)
        self.assertTrue(all(not row["runnable"] for row in rows))


class ToolLibraryApiTests(unittest.TestCase):
    def test_library_api_is_readable_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            with TestClient(create_app(Path(tmp) / "events.db", workspace_root=ROOT)) as client:
                response = client.get("/tools/library?limit=500")
                self.assertEqual(response.status_code, 200)
                body = response.json()
                self.assertGreater(body["summary"]["total"], 100)
                self.assertIn("repo.search", {row["id"] for row in body["tools"]})

                execute = client.post("/tools/library/execute", json={
                    "tool_id": "repository.y",
                    "args": {},
                })
                self.assertEqual(execute.status_code, 503)
                self.assertEqual(execute.json()["detail"], "AUTHENTICATION_NOT_CONFIGURED")

    def test_library_api_repository_execution_is_blocked_even_with_token(self):
        old = os.environ.get("VAIXLNS_API_TOKEN")
        os.environ["VAIXLNS_API_TOKEN"] = "library-test-token"
        repository_tool = next(
            row["id"] for row in ToolLibrary(ROOT).list(limit=5000)["tools"]
            if row["source_kind"] == "github_repository"
        )
        with tempfile.TemporaryDirectory() as tmp:
            try:
                with TestClient(create_app(Path(tmp) / "events.db", workspace_root=ROOT)) as client:
                    blocked = client.post(
                        "/tools/library/execute",
                        headers={"Authorization": "Bearer library-test-token"},
                        json={"tool_id": repository_tool, "args": {}},
                    )
                    self.assertEqual(blocked.status_code, 403)
                    self.assertEqual(blocked.json()["detail"], "TOOL_NOT_LOCAL_ADMITTED")
            finally:
                if old is None:
                    os.environ.pop("VAIXLNS_API_TOKEN", None)
                else:
                    os.environ["VAIXLNS_API_TOKEN"] = old


if __name__ == "__main__":
    unittest.main()
