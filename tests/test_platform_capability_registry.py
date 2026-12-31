import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def load_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class UnifiedProductPlatformRegistryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.platform = load_json("config/platform-capabilities.registry.json")
        cls.providers = load_json("config/integrations.registry.json")

    def test_default_policy_is_deny(self):
        self.assertEqual(self.platform["default_policy"], "deny")
        self.assertEqual(self.providers["default_policy"], "deny")

    def test_four_product_suites_are_registered(self):
        suite_ids = {suite["suite_id"] for suite in self.platform["capability_suites"]}
        self.assertTrue({
            "vercel-platform",
            "floot-app-factory",
            "notion-knowledge",
            "product-hunt-intelligence",
        }.issubset(suite_ids))

    def test_suite_and_capability_ids_are_unique(self):
        suites = self.platform["capability_suites"]
        suite_ids = [suite["suite_id"] for suite in suites]
        self.assertEqual(len(suite_ids), len(set(suite_ids)))
        for suite in suites:
            capability_ids = [cap["id"] for cap in suite["capabilities"]]
            self.assertEqual(len(capability_ids), len(set(capability_ids)))

    def test_external_effects_require_approval(self):
        for suite in self.platform["capability_suites"]:
            for capability in suite["capabilities"]:
                if capability["mode"] in {"external_write", "secret_write"}:
                    self.assertTrue(capability["approval_required"], capability["id"])

    def test_provider_capabilities_remain_discovered(self):
        expected = {"vercel", "floot", "notion", "product-hunt"}
        providers = {item["provider_id"]: item for item in self.providers["providers"]}
        self.assertTrue(expected.issubset(providers))
        for provider_id in expected:
            provider = providers[provider_id]
            self.assertEqual(provider["lifecycle_state"], "DISCOVERED")
            self.assertTrue(provider["capabilities"])
            self.assertTrue(all(c["status"] == "discovered" for c in provider["capabilities"]))


if __name__ == "__main__":
    unittest.main()
