"""Contract tests for the proposed universal AI connectivity manifest.

These tests validate metadata only. They do not authenticate or contact providers.
"""
import json
from pathlib import Path


MANIFEST = Path(__file__).resolve().parents[1] / "config" / "ai_provider_connectivity.v1.json"


def load_manifest():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def test_manifest_is_versioned_and_disabled_by_default():
    data = load_manifest()
    assert data["schema_version"] == "1.0.0"
    assert data["contract_id"] == "VAIXLNS-AI-CONNECTIVITY-001"
    assert data["status"] == "PROPOSED_NOT_RUNTIME_VERIFIED"
    assert data["policy"]["default_state"] == "disabled"
    assert data["policy"]["automatic_provider_fallback"] is False


def test_provider_ids_are_unique_and_sandbox_only():
    data = load_manifest()
    providers = data["providers"]
    ids = [provider["id"] for provider in providers]
    assert len(ids) == len(set(ids))
    assert len(ids) >= 5
    assert all(provider["admission"] == "sandbox_only" for provider in providers)


def test_federated_profiles_are_documented_and_require_admin_setup():
    data = load_manifest()
    profiles = [
        profile
        for provider in data["providers"]
        for profile in provider["auth_profiles"]
        if profile["mode"] == "workload_identity_federation"
    ]
    assert {profile["status"] for profile in profiles} <= {"documented", "limited_beta"}
    assert profiles
    assert all(profile["credentialless"] is True for profile in profiles)
    assert all(profile["requires_admin_setup"] is True for profile in profiles)
    assert all(profile["source"].startswith("https://") for profile in profiles)


def test_unknown_or_key_only_provider_fails_closed():
    data = load_manifest()
    policy = data["fallback_policy"]
    assert policy["unknown_provider"] == "deny"
    assert policy["unsupported_auth_profile"] == "deny"
    assert policy["credentialless_only_and_key_required"] == "deny_with_actionable_status"


def test_no_provider_is_claimed_as_connected():
    data = load_manifest()
    assert all(provider["admission"] != "enabled" for provider in data["providers"])
