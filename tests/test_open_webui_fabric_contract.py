"""Static safety-contract tests for the Open WebUI local AI fabric."""
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "config" / "open_webui_local_ai_fabric.v1.json"
COMPOSE = ROOT / "infra" / "open_webui" / "docker-compose.yml"
ENV_EXAMPLE = ROOT / "infra" / "open_webui" / ".env.example"


class OpenWebUIContractTests(unittest.TestCase):
    def setUp(self):
        self.contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
        self.compose = COMPOSE.read_text(encoding="utf-8")
        self.env_example = ENV_EXAMPLE.read_text(encoding="utf-8")

    def test_contract_is_sandbox_only_and_not_canonical(self):
        self.assertEqual(self.contract["status"], "SANDBOX_GATEWAY_IMPLEMENTED_RUNTIME_NOT_VERIFIED")
        self.assertEqual(self.contract["governance"]["default_admission"], "sandbox_only")
        self.assertEqual(
            self.contract["governance"]["canonical_promotion"],
            "forbidden_without_proof_and_authority_receipt",
        )

    def test_no_public_signup_or_unauthenticated_access(self):
        security = self.contract["security"]
        self.assertTrue(security["authentication_required"])
        self.assertFalse(security["public_signup"])
        self.assertEqual(security["default_new_user_role"], "pending")
        self.assertIn('ENABLE_OLLAMA_API: "false"', self.compose)
        self.assertIn('WEBUI_AUTH: "true"', self.compose)
        self.assertIn('CORS_ALLOW_ORIGIN: http://127.0.0.1:', self.compose)
        self.assertIn('WEBUI_AUTH_COOKIE_SAME_SITE: lax', self.compose)
        self.assertNotIn('CORS_ALLOW_ORIGIN: "*"', self.compose)
        self.assertIn('ENABLE_BEARER_SESSIONS: "true"', self.compose)
        self.assertIn('ENABLE_OLLAMA_API: "false"', self.compose)
        self.assertIn('WEBUI_ADMIN_EMAIL:', self.compose)
        self.assertIn('WEBUI_ADMIN_PASSWORD:', self.compose)
        self.assertIn('ENABLE_SIGNUP: "false"', self.compose)

    def test_sensitive_execution_surfaces_disabled_by_default(self):
        security = self.contract["security"]
        self.assertFalse(security["plugins_enabled"])
        self.assertFalse(security["external_mcp_server_enabled"])
        self.assertTrue(security["gateway_mcp_endpoint_enabled"])
        self.assertFalse(security["workspace_python_tools_enabled"])
        self.assertFalse(security["functions_enabled"])
        self.assertFalse(security["code_execution_enabled"])
        self.assertFalse(security["code_interpreter_enabled"])
        self.assertIn('ENABLE_PLUGINS: "false"', self.compose)
        self.assertIn('ENABLE_TOOL_SERVERS: "false"', self.compose)
        self.assertIn('ENABLE_TOOLS: "false"', self.compose)
        self.assertIn('ENABLE_FUNCTIONS: "false"', self.compose)
        self.assertIn('ENABLE_CODE_EXECUTION: "false"', self.compose)
        self.assertIn('ENABLE_CODE_INTERPRETER: "false"', self.compose)
        self.assertIn('ENABLE_PIP_INSTALL_FRONTMATTER_REQUIREMENTS: "false"', self.compose)

    def test_ollama_is_not_published_and_ui_is_loopback_only(self):
        self.assertIn('"127.0.0.1:', self.compose)
        self.assertNotIn('"11434:', self.compose)
        self.assertTrue(self.contract["runtime"]["ollama_host_port_published"] is False)
        self.assertEqual(self.contract["runtime"]["open_webui_host_bind"], "127.0.0.1")

    def test_secrets_and_images_are_placeholders_not_credentials(self):
        self.assertIn("WEBUI_SECRET_KEY=REPLACE_WITH_RANDOM_SECRET", self.env_example)
        self.assertIn("WEBUI_ADMIN_PASSWORD=REPLACE_WITH_LOCAL_ADMIN_PASSWORD", self.env_example)
        self.assertIn("OPEN_WEBUI_IMAGE=ghcr.io/open-webui/open-webui@sha256:", self.env_example)
        self.assertIn("OLLAMA_IMAGE=ollama/ollama@sha256:", self.env_example)
        self.assertNotIn("sk-", self.env_example)

    def test_live_acceptance_runner_exercises_real_stack(self):
        runner = (ROOT / "infra" / "open_webui" / "run-local.ps1").read_text(encoding="utf-8")
        for marker in ("docker compose", "/api/chat/completions", "/mcp", "TAMPER_DETECTED=true", "Ollama recovery"):
            self.assertIn(marker, runner)
        self.assertIn("WEBUI_ADMIN_PASSWORD", runner)

    def test_direct_ollama_path_is_explicitly_not_governed(self):
        governance = self.contract["governance"]
        self.assertFalse(governance["direct_ollama_calls_bypass_vx_audit_gateway"])
        self.assertEqual(
            governance["production_enablement"],
            "blocked_until_live_gateway_ollama_mcp_and_audit_acceptance_pass",
        )


if __name__ == "__main__":
    unittest.main()
