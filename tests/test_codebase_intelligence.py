import tempfile
import unittest
from pathlib import Path
from codebase_intelligence import CodebaseScanner

class CodebaseScannerTests(unittest.TestCase):
    def test_extracts_modules_functions_classes_and_imports(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pkg").mkdir()
            (root / "pkg" / "core.py").write_text(
                "import json\nfrom pathlib import Path\n\n"
                "class Engine:\n    def run(self):\n        return json.dumps({})\n\n"
                "async def start():\n    return Path('.')\n", encoding="utf-8")
            result = CodebaseScanner().scan(root)
            kinds = [node.kind for node in result.nodes]
            self.assertEqual(result.files_scanned, 1)
            self.assertIn("module", kinds)
            self.assertIn("class", kinds)
            self.assertEqual(kinds.count("function"), 2)
            self.assertEqual(kinds.count("import"), 2)
            self.assertTrue(any(edge.relation == "DECLARES" for edge in result.edges))
            self.assertTrue(any(edge.relation == "IMPORTS" for edge in result.edges))

    def test_is_deterministic_and_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "sample.py"
            source.write_text("def alpha():\n    return 1\n", encoding="utf-8")
            before = source.read_bytes()
            scanner = CodebaseScanner()
            first, second = scanner.scan(root), scanner.scan(root)
            self.assertEqual(first.fingerprint, second.fingerprint)
            self.assertEqual(source.read_bytes(), before)

    def test_skips_sensitive_names_and_excluded_directories(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".venv").mkdir()
            (root / ".venv" / "hidden.py").write_text("def hidden(): pass\n", encoding="utf-8")
            (root / ".env").write_text("TOKEN=do-not-read\n", encoding="utf-8")
            (root / "visible.py").write_text("def visible(): pass\n", encoding="utf-8")
            result = CodebaseScanner().scan(root)
            paths = {node.path for node in result.nodes}
            self.assertEqual(paths, {"visible.py"})
            self.assertNotIn("do-not-read", result.to_json())

    def test_records_syntax_errors_without_aborting_scan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "bad.py").write_text("def broken(:\n", encoding="utf-8")
            (root / "good.py").write_text("VALUE = 1\n", encoding="utf-8")
            result = CodebaseScanner().scan(root)
            self.assertEqual(result.files_scanned, 1)
            self.assertEqual(result.files_skipped, 1)
            self.assertEqual(result.diagnostics[0]["kind"], "syntax_error")

    def test_rejects_non_directory_and_invalid_limits(self):
        with tempfile.TemporaryDirectory() as tmp:
            file_path = Path(tmp) / "file.txt"
            file_path.write_text("x", encoding="utf-8")
            with self.assertRaises(ValueError):
                CodebaseScanner().scan(file_path)
        with self.assertRaises(ValueError):
            CodebaseScanner(max_files=0)

if __name__ == "__main__":
    unittest.main()
