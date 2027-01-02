"""Static contract tests for the additive Spec Kit feature artifacts."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FEATURE = ROOT / "specs" / "001-spec-kit-integration"


def test_spec_kit_feature_artifacts_exist():
    for name in ("spec.md", "plan.md", "tasks.md", "research.md"):
        assert (FEATURE / name).is_file()


def test_constitution_preserves_vaixlns_authority_boundary():
    text = (ROOT / ".specify" / "memory" / "constitution.md").read_text(encoding="utf-8")
    assert "not an authority engine" in text
    assert "Default execution mode is proposal/read-only" in text
    assert "Only an authorized governance process may assign CANONICAL" in text


def test_specification_has_traceable_requirements_and_gates():
    text = (FEATURE / "spec.md").read_text(encoding="utf-8")
    for token in ("FR-001", "FR-010", "NFR-001", "Acceptance scenarios", "fail-closed"):
        assert token.casefold() in text.casefold()


def test_tasks_require_requirement_and_evidence_links():
    text = (FEATURE / "tasks.md").read_text(encoding="utf-8")
    assert "Requirement:" in text
    assert "evidence reference" in text.casefold()
    assert "No task in this initial plan is represented as executed." in text


def test_ui_guide_does_not_claim_live_implementation():
    text = (ROOT / "docs" / "ui" / "VAIXLNS_SPEC_KIT_WORKFLOW_UI_V1.md").read_text(encoding="utf-8")
    assert "not yet implemented in the live dashboard" in text
    assert "No “Run”, “Approve”, “Deploy”, or “Promote” control" in text
