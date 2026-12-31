import json

from integrations.yamori_adapter import YamoriAdapter


def test_yamori_adapter_confines_and_marks_evidence_untrusted(tmp_path):
    payload = {"file": "workspace/example.py", "stages": [{"id": 1, "text": "read-only"}]}
    evidence = tmp_path / ".yamori"
    evidence.mkdir()
    path = evidence / "sample.json"
    path.write_text(json.dumps(payload), encoding="utf-8")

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


def test_yamori_adapter_rejects_escape(tmp_path):
    adapter = YamoriAdapter(tmp_path)
    try:
        adapter.read_json("../outside.json")
    except ValueError as exc:
        assert str(exc) == "YAMORI_PATH_OUTSIDE_WORKSPACE"
    else:
        raise AssertionError("path escape was accepted")


def test_yamori_adapter_rejects_non_object_json(tmp_path):
    evidence = tmp_path / ".yamori"
    evidence.mkdir()
    (evidence / "list.json").write_text("[]", encoding="utf-8")
    adapter = YamoriAdapter(tmp_path)
    try:
        adapter.read_json(".yamori/list.json")
    except ValueError as exc:
        assert str(exc) == "YAMORI_EVIDENCE_MUST_BE_OBJECT"
    else:
        raise AssertionError("non-object evidence was accepted")
