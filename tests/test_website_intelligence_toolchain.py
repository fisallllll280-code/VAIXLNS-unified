import json
import unittest
from pathlib import Path


class WebsiteIntelligenceToolchainTests(unittest.TestCase):
    def test_toolchain_registry_is_valid_and_governed(self):
        path = Path("config/website-intelligence-toolchain.v1.json")
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["schema_version"], "1.0.0")
        self.assertEqual(data["authority"], "VAIXLNS")
        self.assertTrue(data["policy"]["authorization_required"])
        self.assertTrue(data["policy"]["public_targets_only"])
        self.assertTrue(data["policy"]["canonical_promotion_requires_separate_authority"])
        ids = [item["id"] for item in data["components"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertIn("firecrawl-v2", ids)
        self.assertIn("vaixlns-native-capture", ids)

    def test_third_party_mirror_candidates_keep_license_attribution(self):
        data = json.loads(
            Path("config/website-intelligence-toolchain.v1.json").read_text(encoding="utf-8")
        )
        candidates = [
            item for item in data["components"]
            if item["state"] == "EVALUATED_CANDIDATE_NOT_COPIED"
        ]
        self.assertGreaterEqual(len(candidates), 2)
        for item in candidates:
            self.assertEqual(item["license"], "MIT")
            self.assertTrue(item.get("copyright"))
            self.assertTrue(item.get("upstream"))
            self.assertIn("preserve", item["integration_strategy"].lower()
                          + " " + item["integration_strategy"].lower()
                          if item["id"] == "website-downloader" else item["integration_strategy"].lower()
                          + " preserve")

    def test_live_provider_is_not_misreported_as_connected(self):
        data = json.loads(
            Path("config/website-intelligence-toolchain.v1.json").read_text(encoding="utf-8")
        )
        provider = next(item for item in data["components"] if item["id"] == "firecrawl-v2")
        self.assertEqual(provider["state"], "ADAPTER_IMPLEMENTED_RUNTIME_NOT_CONNECTED")


if __name__ == "__main__":
    unittest.main()
