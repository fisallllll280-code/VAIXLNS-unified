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


def test_current_note_state_detects_post_write_tampering(tmp_path):
    vault = make_vault(tmp_path)
    vault.write_note("notes/Alpha.md", "original")
    assert vault.verify_current_notes()
    (tmp_path / "notes" / "Alpha.md").write_text("changed", encoding="utf-8")
    assert not vault.verify_current_notes()


def test_current_note_state_accepts_latest_overwrite(tmp_path):
    vault = make_vault(tmp_path)
    vault.write_note("notes/Alpha.md", "first")
    vault.write_note("notes/Alpha.md", "second")
    assert vault.verify_current_notes()

from integrations.knowledge_vault import AgentCapabilities, KnowledgeVaultAgentGateway


def test_agent_gateway_enforces_separate_scopes(tmp_path):
    vault = make_vault(tmp_path)
    vault.write_note("notes/public.md", "safe")
    gateway = KnowledgeVaultAgentGateway(
        vault, AgentCapabilities(read_paths=("notes",), write_paths=("skills/drafts",))
    )
    assert gateway.dispatch({"operation": "read_note", "path": "notes/public.md"})["content"] == "safe"
    with pytest.raises(AccessDenied, match="AGENT_WRITE_SCOPE_DENIED"):
        gateway.dispatch({"operation": "write_note", "path": "notes/public.md", "content": "overwrite"})


def test_agent_gateway_creates_inert_skill_draft_only(tmp_path):
    gateway = KnowledgeVaultAgentGateway(make_vault(tmp_path))
    result = gateway.dispatch({
        "operation": "create_skill_draft", "name": "Research Digest",
        "purpose": "Summarize approved sources.", "steps": ["Read source", "Cite claims"],
        "source_refs": ["source:abc"],
    })
    assert result["status"] == "draft_created"
    assert result["execution"] == "disabled"
    assert result["approval_required"] is True


def test_agent_gateway_rejects_unknown_execution_operation(tmp_path):
    gateway = KnowledgeVaultAgentGateway(make_vault(tmp_path))
    with pytest.raises(AccessDenied, match="AGENT_OPERATION_NOT_ALLOWED"):
        gateway.dispatch({"operation": "execute_skill", "path": "skills/drafts/a.md"})


def test_agent_gateway_rejects_extra_request_fields(tmp_path):
    gateway = KnowledgeVaultAgentGateway(make_vault(tmp_path))
    with pytest.raises(VaultError, match="INVALID_AGENT_REQUEST"):
        gateway.dispatch({"operation": "read_note", "path": "notes/a.md", "shell": "no"})


def test_initialize_vault_creates_obsidian_openable_layout(tmp_path):
    from integrations.knowledge_vault import initialize_vault

    result = initialize_vault(tmp_path / "vault")
    assert result["obsidian_compatible"] is True
    assert (tmp_path / "vault" / "notes" / "VAIXLNS_HOME.md").exists()
    vault = KnowledgeVault(VaultConfig(root=tmp_path / "vault"))
    index = vault.build_index()
    assert "notes/Knowledge Index.md" in index.notes
    assert "notes/Sources Index.md" in index.notes
    assert "notes/Skills Index.md" in index.notes
    assert vault.verify_ledger()
    assert vault.verify_current_notes()


def test_initialize_vault_preserves_existing_user_note(tmp_path):
    from integrations.knowledge_vault import initialize_vault

    root = tmp_path / "vault"
    (root / "notes").mkdir(parents=True)
    existing = root / "notes" / "VAIXLNS_HOME.md"
    existing.write_text("my existing note", encoding="utf-8")
    result = initialize_vault(root)
    assert result["preserved"] == ["notes/VAIXLNS_HOME.md"]
    assert existing.read_text(encoding="utf-8") == "my existing note"


def test_skill_drafts_are_included_in_note_graph(tmp_path):
    gateway = KnowledgeVaultAgentGateway(make_vault(tmp_path))
    result = gateway.dispatch({
        "operation": "create_skill_draft", "name": "Linked Skill",
        "purpose": "Demonstrate graph inclusion.", "steps": ["Review evidence"],
        "source_refs": [],
    })
    index = gateway.vault.build_index()
    assert result["path"] in index.notes


def test_mcp_server_factory_registers_local_server(tmp_path):
    pytest.importorskip("mcp")
    from integrations.knowledge_vault.mcp_server import create_server

    server = create_server(tmp_path / "mcp-vault")
    assert server is not None
    assert (tmp_path / "mcp-vault" / "notes" / "VAIXLNS_HOME.md").exists()
