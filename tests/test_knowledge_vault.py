from pathlib import Path

import pytest

from integrations.knowledge_vault import (
    AccessDenied,
    KnowledgeVault,
    VaultConfig,
    VaultError,
    compile_skill_draft,
)


def make_vault(tmp_path: Path) -> KnowledgeVault:
    return KnowledgeVault(VaultConfig(
        root=tmp_path,
        read_paths=("notes", "sources", "skills"),
        write_paths=("notes", "skills/drafts"),
    ))


def test_write_read_and_hash_chain(tmp_path):
    vault = make_vault(tmp_path)
    event = vault.write_note("notes/Alpha.md", "# Alpha\nSee [[Beta]].")
    vault.write_note("notes/Beta.md", "# Beta")
    assert vault.read_note("notes/Alpha.md").startswith("# Alpha")
    assert event.sequence == 1
    assert vault.verify_ledger()
    assert [e.sequence for e in vault.events()] == [1, 2]


def test_index_builds_links_backlinks_and_unresolved(tmp_path):
    vault = make_vault(tmp_path)
    vault.write_note("notes/Alpha.md", "Links: [[Beta]] and [[Missing]].")
    vault.write_note("notes/Beta.md", "# Beta")
    index = vault.build_index()
    assert index.links["notes/Alpha.md"] == ("notes/Beta.md",)
    assert index.backlinks["notes/Beta.md"] == ("notes/Alpha.md",)
    assert index.unresolved["notes/Alpha.md"] == ("Missing",)


def test_read_and_write_capabilities_are_separate(tmp_path):
    vault = KnowledgeVault(VaultConfig(root=tmp_path, read_paths=("notes",), write_paths=()))
    with pytest.raises(AccessDenied, match="WRITE_NOT_ALLOWED"):
        vault.write_note("notes/nope.md", "x")


@pytest.mark.parametrize("path", ["../escape.md", "/tmp/escape.md", ".vaixlns/events.md", "notes/file.txt"])
def test_unsafe_paths_are_rejected(tmp_path, path):
    vault = make_vault(tmp_path)
    with pytest.raises(AccessDenied):
        vault.write_note(path, "x")


def test_symlink_escape_is_rejected(tmp_path):
    vault = make_vault(tmp_path)
    outside = tmp_path.parent / "outside"
    outside.mkdir()
    (tmp_path / "notes").symlink_to(outside, target_is_directory=True)
    with pytest.raises(AccessDenied, match="SYMLINK_PATH_REJECTED"):
        vault.write_note("notes/escape.md", "x")


def test_ledger_tampering_is_detected(tmp_path):
    vault = make_vault(tmp_path)
    vault.write_note("notes/Alpha.md", "original")
    ledger = tmp_path / ".vaixlns" / "events.jsonl"
    ledger.write_text(ledger.read_text().replace('"operation": "write"', '"operation": "tampered"'))
    assert not vault.verify_ledger()


def test_skill_compiler_creates_non_executable_draft():
    draft = compile_skill_draft(
        name="Weekly Research", purpose="Collect and summarize approved sources.",
        steps=["Find sources", "Record citations"], source_refs=["source:123"],
    )
    assert "status: draft" in draft
    assert "execution: disabled" in draft
    assert "approval_required: true" in draft
    assert "1. Find sources" in draft


def test_skill_compiler_rejects_empty_procedure():
    with pytest.raises(VaultError, match="INVALID_SKILL_STEPS"):
        compile_skill_draft(name="Empty", purpose="No steps", steps=[])
