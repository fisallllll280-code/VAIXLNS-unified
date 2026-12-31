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

    def test_unknown_tool_denied_before_execution(self):
        grant = self.gateway.scoped_grant("e1", "tool:unknown")
        self.assertFalse(self.gateway.grant_valid(grant, "e1", "tool:unknownx"))
        self.assertFalse(self.gateway.grant_valid(grant, "e2", "tool:unknown"))

    def test_expired_grant_denied(self):
        grant = {"execution_id":"e1","capability":"tool:github.read_file","expires_at":1}
        self.assertFalse(self.gateway.grant_valid(grant, "e1", "tool:github.read_file"))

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

    def test_models_requires_auth(self):
        self.assertEqual(self.client.get("/v1/models").status_code, 401)

if __name__ == "__main__":
    unittest.main()
