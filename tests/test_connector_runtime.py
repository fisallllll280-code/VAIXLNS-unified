"""Contract and security regression tests for the connector runtime."""
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

from integrations.connector_runtime.adapters import ConnectorError, ReadOnlyHttpAdapter
from integrations.connector_runtime.registry import ConnectorRegistry, RegistryError


def manifest(**overrides):
    row = {
        "id": "sample-api", "display_name": "Sample API",
        "adapter": "readonly-http-json", "base_url_env": "API_BASE",
        "auth_token_env": "API_TOKEN", "allowed_hosts": ["127.0.0.1"],
        "allowed_paths": ["/health"], "methods": ["GET"],
        "timeout_seconds": 2, "max_response_bytes": 1024,
        "enabled": True, "mode": "read-only",
    }
    row.update(overrides)
    return {"schema_version": "1.0.0", "connectors": [row]}


class RegistryTests(unittest.TestCase):
    def test_valid_manifest_loads(self):
        registry = ConnectorRegistry.from_dict(manifest())
        self.assertEqual(registry.summary()["count"], 1)

    def test_duplicate_ids_rejected(self):
        raw = manifest()
        raw["connectors"].append(dict(raw["connectors"][0]))
        with self.assertRaisesRegex(RegistryError, "DUPLICATE"):
            ConnectorRegistry.from_dict(raw)

    def test_write_method_rejected(self):
        with self.assertRaisesRegex(RegistryError, "WRITE_METHODS"):
            ConnectorRegistry.from_dict(manifest(methods=["GET", "POST"]))

    def test_unsafe_path_rejected(self):
        with self.assertRaisesRegex(RegistryError, "INVALID_ALLOWED_PATHS"):
            ConnectorRegistry.from_dict(manifest(allowed_paths=["/health/../admin"]))

    def test_invalid_timeout_rejected(self):
        with self.assertRaisesRegex(RegistryError, "INVALID_TIMEOUT"):
            ConnectorRegistry.from_dict(manifest(timeout_seconds=0))


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.spec = ConnectorRegistry.from_dict(manifest()).get("sample-api")

    def test_disabled_connector_fails_closed(self):
        spec = ConnectorRegistry.from_dict(manifest(enabled=False)).get("sample-api")
        with self.assertRaisesRegex(ConnectorError, "CONNECTOR_DISABLED"):
            ReadOnlyHttpAdapter(spec, {"API_BASE": "http://127.0.0.1"}).get_json("/health")

    def test_unlisted_path_rejected(self):
        with self.assertRaisesRegex(ConnectorError, "PATH_NOT_ALLOWED"):
            ReadOnlyHttpAdapter(self.spec, {"API_BASE": "http://127.0.0.1"}).get_json("/admin")

    def test_non_loopback_http_rejected(self):
        with self.assertRaisesRegex(ConnectorError, "HTTPS_REQUIRED"):
            ReadOnlyHttpAdapter(self.spec, {"API_BASE": "http://example.com"}).get_json("/health")

    def test_host_allowlist_enforced(self):
        with self.assertRaisesRegex(ConnectorError, "HOST_NOT_ALLOWED"):
            ReadOnlyHttpAdapter(self.spec, {"API_BASE": "https://example.com"}).get_json("/health")

    def test_url_credentials_rejected(self):
        with self.assertRaisesRegex(ConnectorError, "INVALID_BASE_URL"):
            ReadOnlyHttpAdapter(self.spec, {"API_BASE": "https://user:pass@127.0.0.1"}).get_json("/health")

    def test_supabase_api_key_header_is_supported_without_exposing_value(self):
        raw = manifest()["connectors"][0]
        raw.update({"api_key_env": "SUPABASE_ANON_KEY", "api_key_header": "apikey",
                    "allowed_hosts": ["*.supabase.co"]})
        spec = ConnectorRegistry.from_dict({"schema_version": "1.0.0", "connectors": [raw]}).get("sample-api")
        adapter = ReadOnlyHttpAdapter(spec, {"API_BASE": "https://demo.supabase.co",
                                             "SUPABASE_ANON_KEY": "never-print-this"})
        self.assertEqual(adapter.spec.api_key_header, "apikey")
        self.assertNotIn("never-print-this", repr(adapter.spec))

    def test_api_key_header_is_allowlisted(self):
        raw = manifest()["connectors"][0]
        raw.update({"api_key_env": "SUPABASE_ANON_KEY", "api_key_header": "Host"})
        with self.assertRaisesRegex(RegistryError, "INVALID_API_KEY_HEADER"):
            ConnectorRegistry.from_dict({"schema_version": "1.0.0", "connectors": [raw]})

    def test_api_key_header_is_sent_to_allowlisted_local_provider(self):
        captured = {}
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                captured["api_key"] = self.headers.get("apikey")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"status":"ok"}')
            def log_message(self, *args):
                pass
        server = HTTPServer(("127.0.0.1", 0), Handler)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            raw = manifest()["connectors"][0]
            raw.update({"api_key_env": "SUPABASE_ANON_KEY", "api_key_header": "apikey"})
            spec = ConnectorRegistry.from_dict({"schema_version": "1.0.0", "connectors": [raw]}).get("sample-api")
            base = "http://127.0.0.1:" + str(server.server_port)
            result = ReadOnlyHttpAdapter(spec, {"API_BASE": base,
                                                "SUPABASE_ANON_KEY": "local-test-key"}).get_json("/health")
            self.assertEqual(result, {"status": "ok"})
            self.assertEqual(captured.get("api_key"), "local-test-key")
        finally:
            server.shutdown()
            thread.join(timeout=2)
            server.server_close()


if __name__ == "__main__":
    unittest.main()
