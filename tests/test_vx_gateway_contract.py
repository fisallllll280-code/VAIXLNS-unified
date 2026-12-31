import asyncio, hashlib, json, os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient

class GatewayContractTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ.update({
            "VX_GATEWAY_API_KEY": "test-key",
            "VX_OLLAMA_MODEL": "tiny-test",
            "VX_LEDGER_PATH": str(Path(self.tmp.name) / "ledger.sqlite3"),
        })
        from infra.vx_gateway import app as gateway
        gateway.API_KEY = "test-key"
        gateway.MODEL = "tiny-test"
        gateway.LEDGER_PATH = os.environ["VX_LEDGER_PATH"]
        self.gateway = gateway
        self.client_ctx = TestClient(gateway.app)
        self.client = self.client_ctx.__enter__()

    def tearDown(self):
        self.client_ctx.__exit__(None, None, None)
        self.tmp.cleanup()

    def headers(self):
        return {"Authorization": "Bearer test-key"}

    def test_unknown_model_denied(self):
        response = self.client.post("/v1/chat/completions", headers=self.headers(),
            json={"model": "not-registered", "messages": [{"role":"user","content":"hi"}]})
        self.assertEqual(response.status_code, 403)

    def test_unknown_tool_has_no_admissible_grant(self):
        grant = {"execution_id":"e1","capability":"tool:unknown","expires_at":9999999999,"signature":"invalid"}
        self.assertFalse(self.gateway.grant_valid(grant, "e1", "tool:unknown"))
        self.assertFalse(self.gateway.grant_valid(grant, "e2", "tool:unknown"))

    def test_grant_is_signed_execution_scoped_and_policy_bound(self):
        grant = self.gateway.scoped_grant("e1", "tool:github.read_file")
        self.assertTrue(self.gateway.grant_valid(grant, "e1", "tool:github.read_file"))
        self.assertFalse(self.gateway.grant_valid(grant, "e2", "tool:github.read_file"))
        changed = dict(grant, capability="tool:unknown")
        self.assertFalse(self.gateway.grant_valid(changed, "e1", "tool:unknown"))

    def test_expired_grant_denied(self):
        with patch("infra.vx_gateway.app.time.time", return_value=100):
            grant = self.gateway.scoped_grant("e1", "tool:github.read_file")
        with patch("infra.vx_gateway.app.time.time", return_value=200):
            self.assertFalse(self.gateway.grant_valid(grant, "e1", "tool:github.read_file"))

    def test_mcp_unknown_tool_denied(self):
        response = self.client.post("/mcp", headers=self.headers(), json={
            "jsonrpc":"2.0","id":1,"method":"tools/call",
            "params":{"name":"github.delete_repository","arguments":{"path":"README.md"}}
        })
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["result"]["isError"])
        self.assertIn("TOOL_NOT_ADMITTED", response.text)

    def test_registered_model_tool_executes_through_policy_and_ledger(self):
        async def fake_ollama(messages, *, tools, options=None, stream=False):
            if tools:
                return {"message":{"tool_calls":[{
                    "id":"call-1",
                    "function":{"name":"github_read_file","arguments":{"path":"README.md"}}
                }]}}
            return {"message":{"content":"README summary"}}
        fake_file = {
            "path":"README.md","content":"readme","sha":"abc",
            "content_sha256":hashlib.sha256(b"readme").hexdigest()
        }
        with patch.object(self.gateway, "ollama_chat", fake_ollama), patch.object(self.gateway, "github_read", return_value=fake_file):
            response = self.client.post("/v1/chat/completions", headers=self.headers(), json={
                "model":"tiny-test","messages":[{"role":"user","content":"Call github_read_file to read README"}]
            })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["choices"][0]["message"]["content"], "README summary")
        event_types = [event.event_type for event in self.gateway.ledger.events()]
        self.assertIn("VX_GATEWAY_TOOL_DECISION", event_types)
        self.assertIn("VX_GATEWAY_TOOL_RESULT", event_types)
        self.assertIn("VX_GATEWAY_MCP_REQUEST", event_types)
        self.assertIn("VX_GATEWAY_MCP_DECISION", event_types)
        self.assertIn("VX_GATEWAY_MCP_RESULT", event_types)
        self.assertIn("VX_GATEWAY_VERIFICATION", event_types)
        tool_result = next(event for event in self.gateway.ledger.events() if event.event_type == "VX_GATEWAY_TOOL_RESULT")
        mcp_result = next(event for event in self.gateway.ledger.events() if event.event_type == "VX_GATEWAY_MCP_RESULT" and event.payload.get("status") == "SUCCESS")
        self.assertEqual(tool_result.aggregate_id, mcp_result.aggregate_id)

    def test_unregistered_model_tool_is_denied(self):
        async def fake_ollama(messages, *, tools, options=None, stream=False):
            return {"message":{"tool_calls":[{
                "id":"call-2",
                "function":{"name":"github_delete_repository","arguments":{"path":"README.md"}}
            }]}}
        with patch.object(self.gateway, "ollama_chat", fake_ollama), patch.object(self.gateway, "github_read") as reader:
            response = self.client.post("/v1/chat/completions", headers=self.headers(), json={
                "model":"tiny-test","messages":[{"role":"user","content":"delete repository"}]
            })
        self.assertEqual(response.status_code, 403)
        reader.assert_not_called()

    def test_stream_endpoint_emits_openai_sse(self):
        async def fake_stream(messages, *, tools, options=None):
            yield {"message":{"content":"live "}}
            yield {"message":{"content":"stream"}}
        with patch.object(self.gateway, "ollama_stream", fake_stream):
            response = self.client.post("/v1/chat/completions", headers=self.headers(), json={
                "model":"tiny-test","messages":[{"role":"user","content":"hello"}],"stream":True
            })
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/event-stream", response.headers["content-type"])
        self.assertIn("live ", response.text)
        self.assertIn("stream", response.text)
        self.assertIn("data: [DONE]", response.text)

    def test_hash_chain_survives_restart_and_detects_tamper(self):
        path = Path(self.tmp.name) / "persist.sqlite3"
        from infra.durable_store import DurableEventStore
        store = DurableEventStore(path)
        store.append(event_id="one", event_type="REQUEST", aggregate_id="x", actor_id="test", payload={"sha256": hashlib.sha256(b"x").hexdigest()})
        self.assertTrue(store.verify_integrity())
        store.close()
        reopened = DurableEventStore(path)
        self.assertTrue(reopened.verify_integrity())
        reopened._conn.execute("UPDATE events SET payload_json='{}' WHERE event_id='one'")
        reopened._conn.commit()
        self.assertFalse(reopened.verify_integrity())
        reopened.close()

    def test_github_tool_is_only_exposed_on_explicit_user_request(self):
        self.assertTrue(self.gateway.request_wants_github_tool([
            {"role":"user","content":"Call github_read_file for README.md"}
        ]))
        self.assertFalse(self.gateway.request_wants_github_tool([
            {"role":"user","content":"Reply with exactly STREAM_OK"}
        ]))

    def test_openai_generation_parameters_are_mapped_and_bounded(self):
        options = self.gateway.ollama_options({
            "temperature": 9,
            "top_p": -1,
            "seed": 42,
            "max_tokens": 9000,
            "stop": ["END"]
        })
        self.assertEqual(options["temperature"], 2.0)
        self.assertEqual(options["top_p"], 0.01)
        self.assertEqual(options["seed"], 42)
        self.assertEqual(options["num_predict"], 8192)
        self.assertEqual(options["stop"], ["END"])

    def test_unauthorized_chat_request_is_audited(self):
        response = self.client.post("/v1/chat/completions", json={
            "model":"tiny-test","messages":[{"role":"user","content":"no auth"}]
        })
        self.assertEqual(response.status_code, 401)
        event_types = {event.event_type for event in self.gateway.ledger.events()}
        self.assertIn("VX_GATEWAY_REQUEST", event_types)
        self.assertIn("VX_GATEWAY_DECISION", event_types)
        self.assertIn("VX_GATEWAY_RESULT", event_types)

    def test_cloud_fallback_is_disabled_without_policy_admission_and_consent(self):
        self.assertFalse(self.gateway.POLICY["cloud_fallback"]["enabled"])
        self.assertFalse(self.gateway.cloud_fallback_allowed({
            "cloud_fallback_consent": True,
            "data_classification": "public"
        }))

    def test_default_deny_policy_admits_only_registered_model_and_tool(self):
        self.assertTrue(self.gateway.policy_allows_model("tiny-test"))
        self.assertFalse(self.gateway.policy_allows_model("unregistered-model"))
        self.assertTrue(self.gateway.policy_allows_tool("github.read_file"))
        self.assertFalse(self.gateway.policy_allows_tool("github.write_file"))

    def test_models_requires_auth(self):
        self.assertEqual(self.client.get("/v1/models").status_code, 401)

if __name__ == "__main__":
    unittest.main()
