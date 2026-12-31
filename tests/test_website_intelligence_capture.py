import tempfile
import unittest
import zipfile
from pathlib import Path

from website_intelligence.capture import (
    CaptureDenied, CapturePolicy, FetchResponse, WebsiteIntelligence,
    _normalize_url, _safe_relative_path,
)

PUBLIC_RESOLVER = lambda host, *args, **kwargs: [
    (None, None, None, None, ("93.184.216.34", 0))
]


class FakeFetcher:
    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    def __call__(self, url, timeout, limit, user_agent):
        self.calls.append(url)
        return self.responses.get(url, FetchResponse(404, url, {}, b""))


class WebsiteIntelligenceTests(unittest.TestCase):
    def test_requires_explicit_authorization(self):
        with self.assertRaisesRegex(CaptureDenied, "EXPLICIT_AUTHORIZATION_REQUIRED"):
            WebsiteIntelligence(CapturePolicy())

    def test_rejects_non_http_and_embedded_credentials(self):
        for url in ("file:///etc/passwd", "https://user:pass@example.com/"):
            with self.assertRaises(CaptureDenied):
                _normalize_url(url)

    def test_rejects_private_and_local_addresses(self):
        from website_intelligence.capture import _safe_host
        for host in ("127.0.0.1", "localhost", "10.0.0.1"):
            with self.assertRaises(CaptureDenied):
                _safe_host(host, PUBLIC_RESOLVER)

    def test_output_paths_are_confined_and_query_stable(self):
        with self.assertRaises(CaptureDenied):
            _safe_relative_path("https://example.com/../secret", page=True)
        first = _safe_relative_path("https://example.com/page?a=1", page=True)
        second = _safe_relative_path("https://example.com/page?a=2", page=True)
        self.assertNotEqual(first, second)

    def test_captures_page_asset_rewrites_and_exports_zip(self):
        root = "https://example.com/"
        css = "https://example.com/assets/site.css"
        image = "https://example.com/assets/logo.svg"
        about = "https://example.com/about/"
        responses = {
            root: FetchResponse(200, root, {"content-type": "text/html"},
                b'<html><head><link rel="stylesheet" href="/assets/site.css"></head>'
                b'<body><img src="/assets/logo.svg"><a href="/about/">About</a></body></html>'),
            css: FetchResponse(200, css, {"content-type": "text/css"},
                b'body{background:url("/assets/logo.svg")}'),
            image: FetchResponse(200, image, {"content-type": "image/svg+xml"}, b'<svg/>'),
            about: FetchResponse(200, about, {"content-type": "text/html"}, b'<html><body>About</body></html>'),
        }
        fake = FakeFetcher(responses)
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "snapshot"
            report = WebsiteIntelligence(
                CapturePolicy(authorized=True, respect_robots=False),
                fetcher=fake, resolver=PUBLIC_RESOLVER
            ).capture(root, out)
            self.assertEqual(report.pages, 2)
            self.assertGreaterEqual(report.resources, 2)
            self.assertTrue((out / "manifest.json").exists())
            self.assertTrue(Path(report.archive_path).exists())
            with zipfile.ZipFile(report.archive_path) as archive:
                self.assertIn("manifest.json", archive.namelist())
                html_copy = archive.read("index.html").decode()
                self.assertNotIn('src="/assets/logo.svg"', html_copy)

    def test_redirects_are_not_followed(self):
        root = "https://example.com/"
        fake = FakeFetcher({root: FetchResponse(
            302, root, {"location": "http://127.0.0.1/"}, b""
        )})
        with tempfile.TemporaryDirectory() as temp:
            report = WebsiteIntelligence(
                CapturePolicy(authorized=True, respect_robots=False),
                fetcher=fake, resolver=PUBLIC_RESOLVER
            ).capture(root, Path(temp) / "site")
            self.assertEqual(report.pages, 0)
            self.assertEqual(report.status, "partial")
            self.assertFalse(any("127.0.0.1" in call for call in fake.calls))

    def test_external_origin_is_not_captured_by_default(self):
        root = "https://example.com/"
        page = b'<html><img src="https://cdn.example.net/image.png"></html>'
        fake = FakeFetcher({root: FetchResponse(200, root, {"content-type": "text/html"}, page)})
        with tempfile.TemporaryDirectory() as temp:
            report = WebsiteIntelligence(
                CapturePolicy(authorized=True, respect_robots=False),
                fetcher=fake, resolver=PUBLIC_RESOLVER
            ).capture(root, Path(temp) / "site")
            self.assertEqual(report.resources, 0)
            self.assertTrue(report.skipped)

    def test_limits_are_bounded(self):
        with self.assertRaisesRegex(CaptureDenied, "MAX_PAGES_OUT_OF_RANGE"):
            CapturePolicy(authorized=True, max_pages=999).validate()


if __name__ == "__main__":
    unittest.main()
