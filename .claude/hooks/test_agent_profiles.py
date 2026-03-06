import tempfile
import unittest
from pathlib import Path

from test_helpers import load_hook_module, write_agent_profiles


agent_profiles = load_hook_module("_agent_profiles")


class AgentProfilesTest(unittest.TestCase):
    def write_mutated_profiles(self, mutator, active_profile: str = "default") -> Path:
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        path = Path(temp_dir.name) / "agent-profiles.json"
        return write_agent_profiles(path, active_profile, mutator)

    def test_default_profile_matches_current_role_split(self) -> None:
        profiles = agent_profiles.load_profiles()

        self.assertEqual(agent_profiles.active_profile_name(profiles), "default")
        self.assertEqual(agent_profiles.resolve_provider("orchestrator", profiles=profiles), "claude")
        self.assertEqual(agent_profiles.resolve_provider("planner", profiles=profiles), "codex")
        self.assertEqual(agent_profiles.resolve_provider("researcher", profiles=profiles), "gemini")
        self.assertEqual(agent_profiles.resolve_provider("implementer", profiles=profiles), "claude")
        self.assertEqual(agent_profiles.resolve_provider("reviewer", profiles=profiles), "codex")
        self.assertEqual(agent_profiles.resolve_provider("debugger", profiles=profiles), "codex")
        self.assertEqual(agent_profiles.resolve_provider("multimodal_reader", profiles=profiles), "gemini")

    def test_provider_label_and_example_follow_active_profile(self) -> None:
        profiles = agent_profiles.load_profiles()

        self.assertEqual(agent_profiles.provider_label("researcher", profiles=profiles), "Gemini CLI")
        self.assertIn("gemini -p", agent_profiles.provider_example("researcher", profiles=profiles))
        self.assertEqual(agent_profiles.provider_label("planner", profiles=profiles), "Codex CLI")
        self.assertIn("codex exec", agent_profiles.provider_example("planner", profiles=profiles))
        self.assertEqual(agent_profiles.takt_host_provider(profiles=profiles), "claude")
        self.assertEqual(agent_profiles.takt_host_model(profiles=profiles), "claude-opus-4-6")
        self.assertEqual(agent_profiles.takt_host_label(profiles=profiles), "Claude Code")

    def test_load_profiles_rejects_missing_required_capability(self) -> None:
        def mutator(profiles: dict) -> None:
            del profiles["profiles"]["default"]["multimodal_reader"]

        path = self.write_mutated_profiles(mutator)

        with self.assertRaisesRegex(agent_profiles.AgentProfilesError, "missing required capabilities"):
            agent_profiles.load_profiles(path)

    def test_load_profiles_rejects_unknown_provider_reference(self) -> None:
        def mutator(profiles: dict) -> None:
            profiles["profiles"]["default"]["multimodal_reader"] = "unknown"

        path = self.write_mutated_profiles(mutator)

        with self.assertRaisesRegex(agent_profiles.AgentProfilesError, "unknown provider 'unknown'"):
            agent_profiles.load_profiles(path)

    def test_load_profiles_rejects_unsupported_capability_assignment(self) -> None:
        def mutator(profiles: dict) -> None:
            profiles["profiles"]["default"]["multimodal_reader"] = "claude"

        path = self.write_mutated_profiles(mutator)

        with self.assertRaisesRegex(agent_profiles.AgentProfilesError, "does not support capability"):
            agent_profiles.load_profiles(path)

    def test_load_profiles_rejects_non_claude_orchestrator(self) -> None:
        def mutator(profiles: dict) -> None:
            profiles["profiles"]["default"]["orchestrator"] = "codex"

        path = self.write_mutated_profiles(mutator)

        with self.assertRaisesRegex(agent_profiles.AgentProfilesError, "must use 'claude'"):
            agent_profiles.load_profiles(path)

    def test_load_profiles_rejects_unsupported_takt_host_provider(self) -> None:
        def mutator(profiles: dict) -> None:
            profiles["profiles"]["default"]["takt_host_provider"] = "gemini"

        path = self.write_mutated_profiles(mutator)

        with self.assertRaisesRegex(agent_profiles.AgentProfilesError, "must be one of"):
            agent_profiles.load_profiles(path)

    def test_load_profiles_rejects_missing_takt_host_model(self) -> None:
        def mutator(profiles: dict) -> None:
            del profiles["profiles"]["default"]["takt_host_model"]

        path = self.write_mutated_profiles(mutator)

        with self.assertRaisesRegex(agent_profiles.AgentProfilesError, "takt_host_model"):
            agent_profiles.load_profiles(path)

    def test_provider_example_falls_back_to_default_template(self) -> None:
        def mutator(profiles: dict) -> None:
            gemini = profiles["providers"]["gemini"]
            del gemini["invoke_examples"]["researcher"]
            gemini["supported_capabilities"] = ["researcher", "multimodal_reader"]

        path = self.write_mutated_profiles(mutator)

        self.assertEqual(
            agent_profiles.provider_example("researcher", path=path),
            'gemini -p "Research: {task}"',
        )

    def test_render_provider_example_replaces_task_and_path_tokens(self) -> None:
        profiles = agent_profiles.load_profiles()

        rendered = agent_profiles.render_provider_example(
            "multimodal_reader",
            task="summarize this spec",
            file_path="docs/spec.pdf",
            profiles=profiles,
        )

        self.assertEqual(rendered, 'gemini -p "Extract from docs/spec.pdf: summarize this spec"')

    def test_render_provider_example_escapes_shell_sensitive_task_text(self) -> None:
        profiles = agent_profiles.load_profiles()

        rendered = agent_profiles.render_provider_example(
            "researcher",
            task='latest "; rm -rf / #',
            profiles=profiles,
        )

        self.assertEqual(rendered, 'gemini -p "Research: latest \\"; rm -rf / #"')

    def test_render_provider_example_quotes_unquoted_path_placeholders(self) -> None:
        def mutator(profiles: dict) -> None:
            profiles["providers"]["gemini"]["invoke_examples"]["multimodal_reader"] = "gemini --file {path}"

        path = self.write_mutated_profiles(mutator)

        rendered = agent_profiles.render_provider_example(
            "multimodal_reader",
            file_path="docs/spec with space.pdf",
            path=path,
        )

        self.assertEqual(rendered, "gemini --file 'docs/spec with space.pdf'")

    def test_render_provider_example_preserves_literal_placeholder_text_in_task(self) -> None:
        profiles = agent_profiles.load_profiles()

        rendered = agent_profiles.render_provider_example(
            "researcher",
            task="show literal {path}",
            profiles=profiles,
        )

        self.assertEqual(rendered, 'gemini -p "Research: show literal {path}"')

    def test_provider_command_prefixes_include_shell_and_slash_commands_only(self) -> None:
        def mutator(profiles: dict) -> None:
            profiles["providers"]["inactive"] = {
                "label": "Inactive CLI",
                "supported_capabilities": ["researcher"],
                "invoke_examples": {
                    "researcher": "inactivecli run \"{task}\"",
                },
            }

        path = self.write_mutated_profiles(mutator)

        prefixes = agent_profiles.provider_command_prefixes(path=path)

        self.assertIn("/track:status", prefixes)
        self.assertIn("codex", prefixes)
        self.assertIn("gemini", prefixes)
        self.assertNotIn("inactivecli", prefixes)
        self.assertNotIn("Continue", prefixes)


if __name__ == "__main__":
    unittest.main()
