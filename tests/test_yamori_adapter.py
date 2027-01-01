import json

import pytest

from integrations.yamori_adapter import (
    MAX_EVIDENCE_BYTES,
    YamoriAdapter,
)


def test_yamori_adapter_confines_and_marks_file_evidence_untrusted(tmp_path):
    payload = {"file": "workspace/example.py", "stages": [{"id": 1, "text": "read-only"}]}
    evidence = tmp_path / ".yamori"
    evidence.mkdir()
    (evidence / "sample.json").write_text(json.dumps(payload), encoding="utf-8")

    adapter = YamoriAdapter(tmp_path)
    item = adapter.read_json(".yamori/sample.json")
    provenance = adapter.to_provenance(item)

    assert item.source == ".yamori/sample.json"
    assert item.content_sha256
    assert provenance["authority"] == "VAIXLNS"
    assert provenance["origin"] == "yamori"
    assert provenance["canonical"] is False
    assert provenance["execution_permitted"] is False
    assert provenance["trust"] == "untrusted_external_evidence"


def test_yamori_adapter_rejects_parent_and_absolute_paths(tmp_path):
    adapter = YamoriAdapter(tmp_path)
    with pytest.raises(ValueError, match="YAMORI_PATH_MUST_BE_RELATIVE"):
        adapter.read_json("../outside.json")
    with pytest.raises(ValueError, match="YAMORI_PATH_MUST_BE_RELATIVE"):
        adapter.read_json(str(tmp_path / "absolute.json"))


def test_yamori_adapter_rejects_symlink_escape(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.json").write_text('{"secret": true}', encoding="utf-8")
    (root / "linked").symlink_to(outside, target_is_directory=True)

    with pytest.raises(ValueError, match="YAMORI_SYMLINK_PATH_BLOCKED"):
        YamoriAdapter(root).read_json("linked/secret.json")


def test_yamori_adapter_rejects_oversized_file_before_unbounded_read(tmp_path):
    evidence = tmp_path / ".yamori"
    evidence.mkdir()
    (evidence / "large.json").write_bytes(b" " * (MAX_EVIDENCE_BYTES + 1))

    with pytest.raises(ValueError, match="YAMORI_EVIDENCE_TOO_LARGE"):
        YamoriAdapter(tmp_path).read_json(".yamori/large.json")


def test_yamori_adapter_rejects_non_object_json(tmp_path):
    evidence = tmp_path / ".yamori"
    evidence.mkdir()
    (evidence / "list.json").write_text("[]", encoding="utf-8")

    with pytest.raises(ValueError, match="YAMORI_EVIDENCE_MUST_BE_OBJECT"):
        YamoriAdapter(tmp_path).read_json(".yamori/list.json")


def test_adapter_ingests_read_only_mcp_tool_result_with_provenance(tmp_path):
    adapter = YamoriAdapter(tmp_path)
    payload = {"hits": [{"file": "core.py", "lines": [10, 20]}]}
    result = {"content": [{"type": "text", "text": json.dumps(payload)}]}

    item = adapter.ingest_mcp_tool_result("find", result)
    provenance = adapter.to_provenance(item)

    assert item.source == "mcp:find"
    assert item.kind == "mcp_tool_result"
    assert item.payload == payload
    assert provenance["tool_name"] == "find"
    assert provenance["canonical"] is False
    assert provenance["execution_permitted"] is False


@pytest.mark.parametrize("tool_name", ["add_note", "propose_change", "save_plan", "done", "unknown"])
def test_adapter_rejects_writes_costly_or_unknown_mcp_tools(tmp_path, tool_name):
    adapter = YamoriAdapter(tmp_path)
    result = {"content": [{"type": "text", "text": '{"ok": true}'}]}

    with pytest.raises(ValueError, match="YAMORI_MCP_TOOL_NOT_ALLOWLISTED"):
        adapter.ingest_mcp_tool_result(tool_name, result)


def test_adapter_rejects_mcp_error_and_malformed_payload(tmp_path):
    adapter = YamoriAdapter(tmp_path)
    with pytest.raises(ValueError, match="YAMORI_MCP_TOOL_FAILED"):
        adapter.ingest_mcp_tool_result("find", {"isError": True})
    with pytest.raises(ValueError, match="YAMORI_MCP_SINGLE_JSON_TEXT_BLOCK_REQUIRED"):
        adapter.ingest_mcp_tool_result("find", {"content": []})
    with pytest.raises(ValueError, match="YAMORI_EVIDENCE_INVALID_JSON"):
        adapter.ingest_mcp_tool_result(
            "find", {"content": [{"type": "text", "text": "not json"}]}
        )


def test_provenance_never_copies_provider_secrets(tmp_path):
    adapter = YamoriAdapter(tmp_path)
    secret = "provider-secret-value"
    result = {
        "content": [
            {
                "type": "text",
                "text": json.dumps({"access_token": secret, "result": "ok"}),
            }
        ]
    }

    item = adapter.ingest_mcp_tool_result("find", result)
    provenance = json.dumps(adapter.to_provenance(item))

    assert secret not in provenance
    assert "access_token" not in provenance
