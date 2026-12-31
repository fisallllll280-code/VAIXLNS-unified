import json
from pathlib import Path


def test_unified_service_registry_covers_requested_connectors():
    root = Path(__file__).resolve().parents[1]
    registry = json.loads((root / "config" / "integrations.registry.json").read_text(encoding="utf-8"))
    providers = {item["provider_id"]: item for item in registry["providers"]}
    expected = {"github", "vercel", "floot", "booking-com", "gmail", "notion", "tinyfish", "product-hunt"}
    assert expected <= providers.keys()
    assert registry["default_policy"] == "deny"
    for provider_id in expected:
        provider = providers[provider_id]
        assert provider["lifecycle_state"] == "DISCOVERED"
        assert provider["evidence"]["verified"] is False
        assert provider["adapter"]["implementation_state"] == "not_started"
        for capability in provider["capabilities"]:
            if capability["access_mode"] in {"non_idempotent_write", "irreversible_external", "secret_write"}:
                assert capability["approval_required"] is True


def test_booking_gmail_and_tinyfish_have_read_only_discovery_paths():
    root = Path(__file__).resolve().parents[1]
    registry = json.loads((root / "config" / "integrations.registry.json").read_text(encoding="utf-8"))
    providers = {item["provider_id"]: item for item in registry["providers"]}
    expected = {"booking-com": "booking.accommodations.search", "gmail": "gmail.messages.search", "tinyfish": "tinyfish.research.read"}
    for provider_id, capability_id in expected.items():
        provider = providers[provider_id]
        capability = next(item for item in provider["capabilities"] if item["capability_id"] == capability_id)
        assert capability["access_mode"] == "read_only"
        assert capability["approval_required"] is False
