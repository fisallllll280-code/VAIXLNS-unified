import json
import unittest
from pathlib import Path

from integrations.unified_catalog import CatalogError, UnifiedIntegrationCatalog, CATALOG_PATH

class UnifiedIntegrationCatalogTests(unittest.TestCase):
    def test_catalog_is_valid_and_covers_expected_connectors(self):
        catalog = UnifiedIntegrationCatalog.from_file()
        result = catalog.list()
        ids = {row["id"] for row in result["integrations"]}
        self.assertGreaterEqual(len(ids), 25)
        self.assertTrue({"github", "vercel", "supabase", "mcpjam", "powerbox", "cloudflare-code-mode", "daybreak-defense-factory", "chatgpt-ads-manager", "avito-ma", "consensus", "shop"} <= ids)
        self.assertEqual(result["summary"]["connected_or_verified"], 0)
        self.assertEqual(result["summary"]["admitted"], 0)

    def test_discovery_does_not_grant_execution(self):
        result = UnifiedIntegrationCatalog.from_file().list(query="github")
        row = result["integrations"][0]
        self.assertEqual(row["admission_state"], "NOT_ADMITTED")
        self.assertFalse(row["writes_enabled"])
        self.assertTrue(row["approval_required"])

    def test_query_and_category_filters(self):
        catalog = UnifiedIntegrationCatalog.from_file()
        self.assertEqual([x["id"] for x in catalog.list(category="database")["integrations"]], ["supabase"])
        self.assertEqual([x["id"] for x in catalog.list(query="cloudflare")["integrations"]], ["cloudflare-code-mode"])

    def test_rejects_write_enabled_entry(self):
        raw = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        raw["integrations"][0]["writes_enabled"] = True
        with self.assertRaises(CatalogError):
            UnifiedIntegrationCatalog(raw)

    def test_rejects_unknown_admission_state(self):
        raw = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        raw["integrations"][0]["admission_state"] = "AUTO_ADMIT"
        with self.assertRaises(CatalogError):
            UnifiedIntegrationCatalog(raw)

if __name__ == "__main__":
    unittest.main()
