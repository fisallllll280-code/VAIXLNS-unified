import hashlib

import pytest
from fastapi.testclient import TestClient

from api.server import create_app
from workspace.editor import EditorError, WorkspaceEditor


def test_editor_lists_and_reads_only_allowlisted_text_files(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    (root / "main.py").write_text("print('hello')\n", encoding="utf-8")
    (root / ".env").write_text("SECRET=value", encoding="utf-8")
    (root / "image.png").write_bytes(b"\x89PNG")
    editor = WorkspaceEditor(tmp_path / "editor.db", root)

    files = editor.list_files()
    assert [item["path"] for item in files] == ["main.py"]
    read = editor.read_file("main.py")
    assert read["content"] == "print('hello')\n"
    assert read["sha256"] == hashlib.sha256(b"print('hello')\n").hexdigest()
    with pytest.raises(EditorError, match="SENSITIVE_FILE_BLOCKED"):
        editor.read_file(".env")
    with pytest.raises(EditorError, match="FILE_TYPE_NOT_ALLOWED"):
        editor.read_file("image.png")


def test_editor_draft_requires_current_digest_and_apply_is_atomic(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    target = root / "app.py"
    target.write_text("before = True\n", encoding="utf-8")
    editor = WorkspaceEditor(tmp_path / "editor.db", root)
    opened = editor.read_file("app.py")

    with pytest.raises(EditorError, match="FILE_CHANGED_SINCE_OPEN"):
        editor.create_draft("app.py", "after = True\n", "stale-digest")

    draft = editor.create_draft("app.py", "after = True\n", opened["sha256"])
    assert draft["status"] == "PENDING"
    assert target.read_text(encoding="utf-8") == "before = True\n"

    applied = editor.apply_draft(draft["id"])
    assert applied["status"] == "APPLIED"
    assert target.read_text(encoding="utf-8") == "after = True\n"
    with pytest.raises(EditorError, match="DRAFT_NOT_PENDING"):
        editor.apply_draft(draft["id"])


def test_editor_detects_conflict_after_draft_creation(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    target = root / "app.js"
    target.write_text("const version = 1;\n", encoding="utf-8")
    editor = WorkspaceEditor(tmp_path / "editor.db", root)
    opened = editor.read_file("app.js")
    draft = editor.create_draft("app.js", "const version = 2;\n", opened["sha256"])
    target.write_text("const version = 3;\n", encoding="utf-8")

    with pytest.raises(EditorError, match="FILE_CHANGED_SINCE_DRAFT"):
        editor.apply_draft(draft["id"])
    assert target.read_text(encoding="utf-8") == "const version = 3;\n"


def test_editor_blocks_traversal_symlinks_and_private_keys(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.py").write_text("secret", encoding="utf-8")
    (root / "linked").symlink_to(outside, target_is_directory=True)
    (root / "private-key.txt").write_text("-----BEGIN PRIVATE KEY-----\nnope\n", encoding="utf-8")
    editor = WorkspaceEditor(tmp_path / "editor.db", root)

    for path in ("../outside/secret.py", "/etc/passwd", "linked/secret.py"):
        with pytest.raises(EditorError):
            editor.read_file(path)
    with pytest.raises(EditorError, match="PRIVATE_KEY_CONTENT_BLOCKED"):
        editor.read_file("private-key.txt")


def test_editor_can_create_a_new_nested_text_file_from_a_draft(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    editor = WorkspaceEditor(tmp_path / "editor.db", root)
    draft = editor.create_draft("apps/demo/index.html", "<h1>Demo</h1>\n", "")
    applied = editor.apply_draft(draft["id"])

    assert applied["status"] == "APPLIED"
    assert (root / "apps/demo/index.html").read_text(encoding="utf-8") == "<h1>Demo</h1>\n"


def test_ide_api_requires_auth_for_mutations_and_serves_editor(tmp_path, monkeypatch):
    monkeypatch.setenv("VAIXLNS_API_TOKEN", "ide-test-secret")
    root = tmp_path / "repo"
    root.mkdir()
    (root / "main.py").write_text("print('hello')\n", encoding="utf-8")
    client = TestClient(create_app(tmp_path / "events.db", workspace_root=root))

    assert client.get("/ide").status_code == 200
    assert client.get("/workspace/editor/tree").status_code == 401
    assert client.get("/workspace/editor/tree", headers={"Authorization": "Bearer ide-test-secret"}).status_code == 200
    assert client.post("/workspace/editor/drafts", json={
        "path": "main.py", "content": "print('changed')\n", "expected_sha": ""
    }).status_code == 401

    auth = {"Authorization": "Bearer ide-test-secret"}
    opened = client.get("/workspace/editor/file?path=main.py", headers=auth).json()
    created = client.post("/workspace/editor/drafts", headers=auth, json={
        "path": "main.py", "content": "print('changed')\n", "expected_sha": opened["sha256"]
    })
    assert created.status_code == 201
    draft_id = created.json()["draft"]["id"]
    applied = client.post(f"/workspace/editor/drafts/{draft_id}/apply", headers=auth, json={})
    assert applied.status_code == 200
    assert (root / "main.py").read_text(encoding="utf-8") == "print('changed')\n"
