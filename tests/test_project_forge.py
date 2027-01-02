import unittest
import tempfile
from pathlib import Path

from workspace.agent_runtime import DurableAgentQueue
from workspace.fabric import WorkspaceFabric

from workspace.project_forge import (
    ProjectBrief,
    ProjectForge,
    ProjectForgeConfig,
    ProjectForgeError,
    build_project_prompt,
)


def enabled_env():
    return {
        "VAIXLNS_PROJECT_FORGE_ENABLED": "true",
        "VX_OPENHANDS_SANDBOX_ATTESTED": "true",
        "VX_OPENHANDS_AGENT_SERVER_URL": "https://agent.example.test",
        "VX_OPENHANDS_SESSION_API_KEY": "session-secret",
        "VX_OPENHANDS_LLM_API_KEY": "llm-secret",
        "VX_OPENHANDS_LLM_MODEL": "provider/model-name",
    }


class FakeProbe:
    def __init__(self, result=None):
        self.result = result or {"status": "health_check_passed"}

    def probe(self):
        return self.result


class FakeState:
    id = "conversation-test-001"
    execution_status = "finished"


class FakeConversation:
    instances = []

    def __init__(self, agent, workspace):
        self.agent = agent
        self.workspace = workspace
        self.state = FakeState()
        self.message = None
        self.ran = False
        self.closed = False
        self.__class__.instances.append(self)

    def send_message(self, message):
        self.message = message

    def run(self):
        self.ran = True

    def close(self):
        self.closed = True


class FakeLLM:
    def __init__(self, **kwargs):
        self.kwargs = kwargs


class FakeWorkspace:
    def __init__(self, **kwargs):
        self.kwargs = kwargs


class ProjectForgeTests(unittest.TestCase):
    def test_disabled_by_default(self):
        env = enabled_env()
        env["VAIXLNS_PROJECT_FORGE_ENABLED"] = "false"
        with self.assertRaisesRegex(ProjectForgeError, "PROJECT_FORGE_DISABLED"):
            ProjectForgeConfig.from_env(env)

    def test_requires_explicit_sandbox_attestation(self):
        env = enabled_env()
        env.pop("VX_OPENHANDS_SANDBOX_ATTESTED")
        with self.assertRaisesRegex(ProjectForgeError, "ISOLATED_SANDBOX_ATTESTATION_REQUIRED"):
            ProjectForgeConfig.from_env(env)

    def test_remote_plain_http_is_rejected(self):
        with self.assertRaisesRegex(ProjectForgeError, "REMOTE_AGENT_SERVER_REQUIRES_HTTPS"):
            ProjectForgeConfig.validate_agent_server_url("http://agent.example.test")

    def test_url_credentials_query_and_fragment_are_rejected(self):
        for url in (
            "https://user:pass@agent.example.test",
            "https://agent.example.test?token=secret",
            "https://agent.example.test#fragment",
        ):
            with self.subTest(url=url), self.assertRaisesRegex(ProjectForgeError, "INVALID_AGENT_SERVER_URL"):
                ProjectForgeConfig.validate_agent_server_url(url)

    def test_valid_config_reads_secrets_without_echoing_them(self):
        config = ProjectForgeConfig.from_env(enabled_env())
        self.assertEqual(config.agent_server_url, "https://agent.example.test")
        status = ProjectForge.configuration_status(enabled_env())
        rendered = str(status)
        self.assertNotIn("session-secret", rendered)
        self.assertNotIn("llm-secret", rendered)
        self.assertTrue(status["configured"])

    def test_project_brief_validates_and_builds_safe_slug(self):
        brief = ProjectBrief.from_mapping({
            "name": "My Cool Project",
            "objective": "Build a tested app",
            "features": ["login", "dashboard"],
            "acceptance_criteria": ["tests pass"],
        })
        self.assertEqual(brief.slug, "my-cool-project")
        self.assertEqual(len(brief.features), 2)

    def test_non_latin_project_name_gets_stable_slug(self):
        brief = ProjectBrief.from_mapping({"name": "مشروعي", "objective": "بناء تطبيق"})
        self.assertTrue(brief.slug.startswith("project-"))
        self.assertEqual(brief.slug, ProjectBrief.from_mapping({
            "name": "مشروعي", "objective": "بناء تطبيق"
        }).slug)

    def test_prompt_requires_real_implementation_and_blocks_deploy(self):
        brief = ProjectBrief.from_mapping({
            "name": "demo",
            "objective": "Build a task management app",
            "features": ["task board"],
        })
        prompt = build_project_prompt(brief, "workspace/projects/demo-123")
        self.assertIn("Implement the requested features", prompt)
        self.assertIn("Run the available formatter", prompt)
        self.assertIn("Do not publish, push, merge, deploy", prompt)
        self.assertIn("DELIVERY_REPORT.md", prompt)
        self.assertIn("workspace/projects/demo-123", prompt)

    def test_agent_run_uses_only_configured_remote_workspace(self):
        FakeConversation.instances.clear()
        config = ProjectForgeConfig.from_env(enabled_env())
        def loader():
            return (lambda value: ("secret", value), FakeConversation, FakeLLM,
                    FakeWorkspace, lambda **kwargs: {"agent": kwargs})
        forge = ProjectForge(config, probe=FakeProbe(), sdk_loader=loader)
        brief = ProjectBrief.from_mapping({
            "name": "Demo", "objective": "Build a tested demonstration app"
        })
        result = forge.run(brief)
        conversation = FakeConversation.instances[-1]
        self.assertEqual(result["status"], "agent_run_returned")
        self.assertEqual(result["conversation_id"], "conversation-test-001")
        self.assertTrue(conversation.ran)
        self.assertTrue(conversation.closed)
        self.assertTrue(conversation.workspace.kwargs["working_dir"].startswith("workspace/projects/demo-"))
        self.assertEqual(conversation.workspace.kwargs["host"], "https://agent.example.test")
        self.assertIn("DELIVERY_REPORT.md", conversation.message)
        self.assertFalse(result["merge_or_deploy_performed"])

    def test_unhealthy_agent_server_prevents_sdk_loading(self):
        config = ProjectForgeConfig.from_env(enabled_env())
        forge = ProjectForge(config, probe=FakeProbe({"status": "unavailable"}),
                             sdk_loader=lambda: self.fail("SDK must not load"))
        brief = ProjectBrief.from_mapping({"name": "Demo", "objective": "Build a demo"})
        with self.assertRaisesRegex(ProjectForgeError, "OPENHANDS_AGENT_SERVER_UNAVAILABLE"):
            forge.run(brief)

    def test_invalid_json_is_rejected(self):
        config = ProjectForgeConfig.from_env(enabled_env())
        forge = ProjectForge(config, probe=FakeProbe(), sdk_loader=lambda: None)
        with self.assertRaisesRegex(ProjectForgeError, "PROJECT_BRIEF_JSON_INVALID"):
            forge.run_json("{broken")


    def test_brief_size_is_bounded_for_durable_queue(self):
        with self.assertRaisesRegex(ProjectForgeError, "PROJECT_BRIEF_TOO_LARGE"):
            ProjectBrief.from_mapping({
                "name": "Big", "objective": "x" * 3900,
                "features": ["feature"] * 20,
            })

    def test_project_forge_jobs_are_single_attempt(self):
        with tempfile.TemporaryDirectory() as directory:
            queue = DurableAgentQueue(Path(directory) / "jobs.db", max_attempts=3)
            job = queue.enqueue("project_forge", "{}", max_attempts=1)
            self.assertEqual(job["max_attempts"], 1)
            queue.claim()
            failed = queue.fail(job["id"], "SAFE_FAILURE_CODE")
            self.assertEqual(failed["status"], "failed")

    def test_worker_restart_does_not_retry_single_attempt_project_forge(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "jobs.db"
            queue = DurableAgentQueue(path, max_attempts=3)
            job = queue.enqueue("project_forge", "{}", max_attempts=1)
            claimed = queue.claim()
            self.assertEqual(claimed["id"], job["id"])
            self.assertEqual(claimed["attempts"], 1)

            restarted = DurableAgentQueue(path, max_attempts=3)
            recovered = restarted.get(job["id"])
            self.assertEqual(recovered["status"], "failed")
            self.assertEqual(recovered["error"], "WORKER_RESTARTED_AFTER_FINAL_ATTEMPT")
            self.assertIsNone(restarted.claim())

    def test_worker_restart_preserves_remaining_attempts_for_retryable_jobs(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "jobs.db"
            queue = DurableAgentQueue(path, max_attempts=3)
            job = queue.enqueue("ordinary_agent", "{}", max_attempts=3)
            first = queue.claim()
            self.assertEqual(first["id"], job["id"])
            self.assertEqual(first["attempts"], 1)

            restarted = DurableAgentQueue(path, max_attempts=3)
            recovered = restarted.get(job["id"])
            self.assertEqual(recovered["status"], "queued")
            second = restarted.claim()
            self.assertEqual(second["id"], job["id"])
            self.assertEqual(second["attempts"], 2)

    def test_project_forge_cannot_run_through_local_analysis_handler(self):
        with tempfile.TemporaryDirectory() as directory:
            fabric = WorkspaceFabric(Path(directory) / "workspace.db", directory)
            with self.assertRaisesRegex(PermissionError, "PROJECT_FORGE_REQUIRES_APPROVED_QUEUE"):
                fabric.run_agent("project_forge", "unapproved task")

if __name__ == "__main__":
    unittest.main()
