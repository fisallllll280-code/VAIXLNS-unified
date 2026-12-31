import tempfile
import unittest
from pathlib import Path

from workspace.chat_intake import (
    ChatIntakeError, capture_from_chat, extract_single_url,
)


class ChatIntakeTests(unittest.TestCase):
    def test_extracts_one_url_from_natural_language(self):
        self.assertEqual(
            extract_single_url("انسخ هذا الموقع إلى مساحة العمل https://example.com/"),
            "https://example.com/",
        )

    def test_rejects_zero_or_multiple_urls(self):
        for prompt in ("انسخ الموقع", "https://a.example https://b.example"):
            with self.assertRaises(ChatIntakeError):
                extract_single_url(prompt)

    def test_requires_explicit_authorization_before_network_capture(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(ChatIntakeError, "EXPLICIT_SOURCE_AUTHORIZATION_REQUIRED"):
                capture_from_chat("انسخ https://example.com", Path(temp), authorized=False)
            self.assertFalse((Path(temp) / "artifacts").exists())


if __name__ == "__main__":
    unittest.main()
