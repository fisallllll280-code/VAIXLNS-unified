"""Static contract tests for governed capacity pooling and tool admission."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "config" / "continuous_capacity_fabric.v1.json"


class ContinuousCapacityFabricTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(CONTRACT.read_text(encoding="utf-8"))

    def test_contract_does_not_claim_infinite_capacity(self):
        self.assertTrue(self.data["capacity_model"]["no_unbounded_or_free_capacity_claims"])
        self.assertIn("unlimited_requests", self.data["prohibited_claims"])
        self.assertIn("unlimited_free_inference", self.data["prohibited_claims"])

    def test_routing_fails_closed(self):
        routing = self.data["routing"]
        self.assertFalse(routing["automatic_fallback"])
        self.assertTrue(routing["never_fallback_on_authentication_failure"])
        self.assertTrue(routing["never_fallback_on_consent_or_scope_failure"])

    def test_integrations_start_disabled_and_read_only(self):
        admission = self.data["integration_admission"]
        self.assertEqual(admission["default_state"], "disabled")
        self.assertTrue(admission["least_privilege"])
        self.assertTrue(admission["read_only_first"])
        self.assertTrue(admission["explicit_user_or_admin_consent"])

    def test_resilience_is_bounded_and_auditable(self):
        resilience = self.data["resilience"]
        self.assertTrue(resilience["bounded_retries"])
        self.assertTrue(resilience["dead_letter_queue"])
        self.assertTrue(resilience["replay_from_immutable_event_log"])

    def test_required_evidence_is_defined(self):
        self.assertGreaterEqual(len(self.data["required_evidence"]), 8)
        self.assertEqual(self.data["promotion"], "requires_tests_evidence_and_authority_receipt")


if __name__ == "__main__":
    unittest.main()
