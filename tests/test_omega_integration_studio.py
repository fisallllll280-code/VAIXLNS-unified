import json
import tempfile
import unittest
from pathlib import Path

from integration_studio.planner import PlanError, ROOT, build_plan


class OmegaIntegrationStudioTests(unittest.TestCase):
    def test_plan_uses_existing_runtime_and_stays_plan_only(self):
        report = build_plan()
        self.assertEqual(report["execution_mode"], "plan-only")
        self.assertEqual(report["approval_policy"], "each")
        self.assertFalse(report["safety"]["remote_writes"])
        self.assertFalse(report["safety"]["resource_provisioning"])
        self.assertFalse(report["safety"]["main_modified"])
        self.assertGreaterEqual(report["repository_inventory"]["connector_registry_entries"], 4)
        self.assertGreaterEqual(report["repository_inventory"]["toolchain_catalog_entries"], 1)
        self.assertTrue(report["verification"]["ui_wired"])

    def test_existing_components_are_reused_not_duplicated(self):
        report = build_plan()
        ids = {item["id"] for item in report["repository_inventory"]["reused_components"]}
        self.assertTrue({
            "connector-runtime", "connector-registry", "repository-ide",
            "project-forge", "durable-agent-queue", "openhands-readiness",
            "toolchain-registry", "provider-readonly-adapters",
        }.issubset(ids))

    def test_required_arcx_workstreams_are_present(self):
        report = build_plan()
        ids = {item["id"] for item in report["workstreams"]}
        self.assertTrue({
            "federated-integration-link-compiler",
            "bounded-adaptive-evolution-planner",
            "universal-model-gateway",
            "bounded-self-provisioning-compute-fabric",
        }.issubset(ids))
        self.assertTrue(all(item["execution_authority"] == "none" for item in report["workstreams"]))

    def test_fail_closed_when_policy_is_weakened(self):
        raw = json.loads((ROOT / "config" / "omega-integration-studio.v1.json").read_text(encoding="utf-8"))
        raw["policy"]["no_deploy"] = False
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config").mkdir()
            (root / "integrations").mkdir()
            (root / "config" / "omega-integration-studio.v1.json").write_text(json.dumps(raw), encoding="utf-8")
            for source, destination in (
                (ROOT / "integrations" / "connector-registry.json", root / "integrations" / "connector-registry.json"),
                (ROOT / "config" / "dev-studio-toolchain.v1.json", root / "config" / "dev-studio-toolchain.v1.json"),
            ):
                destination.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
            with self.assertRaisesRegex(PlanError, "SAFETY_POLICY"):
                build_plan(root)


if __name__ == "__main__":
    unittest.main()
