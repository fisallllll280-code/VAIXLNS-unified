"""Contract tests for the ARC-X unified integration inventory."""
from __future__ import annotations

import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ArcXUnifiedFabricContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads(
            (ROOT / "config" / "arc_x_unified_fabric.v1.json").read_text(encoding="utf-8")
        )

    def test_policy_is_fail_closed_and_non_provisioning(self):
        policy = self.manifest["policy"]
        self.assertEqual(policy["default_decision"], "DENY")
        self.assertEqual(policy["initial_mode"], "READ_ONLY")
        self.assertFalse(policy["writes_enabled"])
        self.assertFalse(policy["auto_merge_enabled"])
        self.assertFalse(policy["deployment_enabled"])
        self.assertFalse(policy["automatic_resource_provisioning_enabled"])
        self.assertFalse(policy["live_provider_connectivity_claimed"])

    def test_all_declared_implementation_and_test_paths_exist(self):
        for component in self.manifest["components"]:
            for relative in component.get("implementation", []) + component.get("tests", []):
                with self.subTest(component=component["id"], path=relative):
                    self.assertTrue((ROOT / relative).is_file(), relative)

    def test_component_statuses_do_not_overclaim_readiness(self):
        components = {item["id"]: item for item in self.manifest["components"]}
        self.assertEqual(
            components["federated-integration-link-compiler"]["status"],
            "IMPLEMENTED_CANDIDATE",
        )
        self.assertEqual(
            components["bounded-adaptive-evolution-planner"]["status"],
            "PARTIAL_NOT_ARC_X_INTEGRATED",
        )
        self.assertEqual(
            components["universal-model-gateway"]["status"],
            "PARTIAL_NOT_UNIVERSAL",
        )
        compute = components["bounded-self-provisioning-compute-fabric"]
        self.assertEqual(compute["status"], "DESIGN_ONLY_NO_PROVISIONER")
        self.assertFalse(compute["provisioning_enabled"])

    def test_manifest_contains_no_secret_values(self):
        serialized = json.dumps(self.manifest).lower()
        for marker in ('"api_key":', '"access_token":', '"password":', '"client_secret":'):
            self.assertNotIn(marker, serialized)


if __name__ == "__main__":
    unittest.main()
