import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class DeveloperToolchainRegistryTests(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads(
            (ROOT / "config" / "dev-studio-toolchain.v1.json").read_text(encoding="utf-8")
        )
        self.tools = {item["id"]: item for item in self.manifest["tools"]}

    def test_default_execution_and_agent_dispatch_are_disabled(self):
        policy = self.manifest["policy"]
        self.assertEqual(policy["default_execution"], "disabled_until_adapter_and_sandbox_verified")
        self.assertEqual(policy["agent_dispatch"], "disabled_until_isolated_runtime_and_task_contract_verified")
        self.assertFalse(policy["auto_merge"])
        self.assertTrue(policy["no_auto_deploy"])

    def test_openhands_is_health_only_and_not_connected(self):
        item = self.tools["openhands-agent-canvas"]
        self.assertEqual(item["state"], "READ_ONLY_HEALTH_ADAPTER_IMPLEMENTED_NOT_CONNECTED")
        self.assertIn("GET /health", item["integration"])
        self.assertIn("GET /server_info", item["integration"])

    def test_spec_kit_is_assessed_not_installed(self):
        item = self.tools["github-spec-kit"]
        self.assertEqual(item["license_status"], "LICENSE_FILE_VERIFIED")
        self.assertEqual(item["state"], "ASSESSED_NOT_INSTALLED")

    def test_miniswe_is_not_admitted_without_license_review(self):
        item = self.tools["mini-swe-agent"]
        self.assertEqual(item["license_status"], "LICENSE_REVIEW_REQUIRED")
        self.assertEqual(item["state"], "CANDIDATE_NOT_ADMITTED")

    def test_dependabot_configuration_exists_and_is_weekly(self):
        config = (ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8")
        self.assertIn('package-ecosystem: "pip"', config)
        self.assertIn('package-ecosystem: "github-actions"', config)
        self.assertEqual(config.count('interval: "weekly"'), 2)
        self.assertNotIn("auto-merge", config.lower())


if __name__ == "__main__":
    unittest.main()
