import importlib.util
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from test_helpers import write_agent_profiles


def load_agent_router_module():
    hooks_dir = Path(__file__).resolve().parent
    module_path = hooks_dir / "agent-router.py"
    sys.path.insert(0, str(hooks_dir))
    spec = importlib.util.spec_from_file_location("agent_router", module_path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


agent_router = load_agent_router_module()


class AgentRouterTest(unittest.TestCase):
    def with_profile(self, active_profile: str, mutator=None):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        config_path = write_agent_profiles(Path(temp_dir.name) / "agent-profiles.json", active_profile, mutator)
        return mock.patch.dict(os.environ, {"CLAUDE_AGENT_PROFILES_PATH": str(config_path)})

    def test_workflow_trigger_wins_over_generic_review(self) -> None:
        agent, trigger, is_multimodal = agent_router.detect_agent("/track:review current change")
        self.assertEqual(agent, "workflow")
        self.assertEqual(trigger, "track")
        self.assertFalse(is_multimodal)

    def test_gemini_research_wins_over_codex_analysis_words(self) -> None:
        agent, trigger, is_multimodal = agent_router.detect_agent(
            "Please analyze the codebase and compare the latest crate options"
        )
        self.assertEqual(agent, "researcher")
        self.assertEqual(trigger, "latest")
        self.assertFalse(is_multimodal)

    def test_planner_used_for_design_prompt_without_research_signal(self) -> None:
        agent, trigger, is_multimodal = agent_router.detect_agent(
            "Help me design the ownership model for this trait"
        )
        self.assertEqual(agent, "planner")
        self.assertEqual(trigger, "design")
        self.assertFalse(is_multimodal)

    def test_multimodal_file_keeps_highest_priority(self) -> None:
        agent, trigger, is_multimodal = agent_router.detect_agent(
            "Review docs/design.pdf and analyze the architecture"
        )
        self.assertEqual(agent, "multimodal_reader")
        self.assertEqual(trigger, "docs/design.pdf")
        self.assertTrue(is_multimodal)

    def test_multimodal_file_allows_trailing_period(self) -> None:
        agent, trigger, is_multimodal = agent_router.detect_agent(
            "Please review this docs/design.pdf."
        )
        self.assertEqual(agent, "multimodal_reader")
        self.assertEqual(trigger, "docs/design.pdf")
        self.assertTrue(is_multimodal)

    def test_multimodal_file_allows_trailing_parenthesis(self) -> None:
        agent, trigger, is_multimodal = agent_router.detect_agent(
            "Look at ./image.png)"
        )
        self.assertEqual(agent, "multimodal_reader")
        self.assertEqual(trigger, "./image.png")
        self.assertTrue(is_multimodal)

    def test_architecture_customizer_always_routes_to_workflow(self) -> None:
        agent, trigger, is_multimodal = agent_router.detect_agent("/architecture-customizer")
        self.assertEqual(agent, "workflow")
        self.assertEqual(trigger, "/architecture-customizer")
        self.assertFalse(is_multimodal)

    def test_conventions_add_always_routes_to_workflow(self) -> None:
        agent, trigger, is_multimodal = agent_router.detect_agent("/conventions:add api-design")
        self.assertEqual(agent, "workflow")
        self.assertEqual(trigger, "/conventions:add")
        self.assertFalse(is_multimodal)

    def test_guide_add_always_routes_to_workflow(self) -> None:
        agent, trigger, is_multimodal = agent_router.detect_agent("/guide:add")
        self.assertEqual(agent, "workflow")
        self.assertEqual(trigger, "/guide:add")
        self.assertFalse(is_multimodal)

    def test_capability_message_uses_template_constant(self) -> None:
        message = agent_router.build_capability_message("planner", "design")
        self.assertEqual(
            message,
            agent_router.CAPABILITY_TEMPLATE.format(
                prefix=agent_router.CAPABILITY_PREFIXES["planner"],
                trigger="design",
                capability="planner",
                provider_label="Codex CLI",
                capability_description=agent_router.CAPABILITY_DESCRIPTIONS["planner"],
                provider_example='codex exec --model gpt-5.3-codex --sandbox read-only --full-auto "Review this Rust design: {description}"',
            ),
        )

    def test_workflow_message_uses_template_constant(self) -> None:
        message = agent_router.build_workflow_message("track")
        self.assertEqual(
            message,
            agent_router.WORKFLOW_TEMPLATE.format(
                prefix=agent_router.WORKFLOW_PREFIX,
                trigger="track",
            ),
        )

    def test_external_guide_message_is_empty_without_matches(self) -> None:
        self.assertEqual(agent_router.build_external_guides_message([]), "")

    def test_external_guide_message_renders_summary_and_usage(self) -> None:
        message = agent_router.build_external_guides_message(
            [
                (
                    {
                        "id": "pg-guide",
                        "summary": ["Use for schema review."],
                        "project_usage": ["Check before changing SQL conventions."],
                    },
                    "postgres",
                )
            ]
        )

        self.assertIn(agent_router.EXTERNAL_GUIDES_PREFIX, message)
        self.assertIn("pg-guide", message)
        self.assertIn("schema review", message)
        self.assertIn("SQL conventions", message)

    def test_build_user_prompt_context_combines_workflow_hint_and_external_guides(self) -> None:
        with mock.patch.object(
            agent_router,
            "find_external_guide_matches",
            return_value=[
                (
                    {
                        "id": "pg-guide",
                        "summary": ["Use for schema review."],
                        "project_usage": ["Check before changing SQL conventions."],
                    },
                    "postgres",
                )
            ],
        ):
            context = agent_router.build_user_prompt_context("/track:plan postgres migration")

        self.assertIsNotNone(context)
        self.assertIn(agent_router.WORKFLOW_PREFIX, context)
        self.assertIn(agent_router.EXTERNAL_GUIDES_PREFIX, context)

    def test_external_guide_message_includes_cache_path_when_present(self) -> None:
        message = agent_router.build_external_guides_message(
            [
                (
                    {
                        "id": "pg-guide",
                        "summary": ["Use for schema review."],
                        "project_usage": ["Check before changing SQL conventions."],
                        "cache_path": ".cache/external-guides/pg-guide.md",
                    },
                    "postgres",
                )
            ]
        )

        self.assertIn("cache path: .cache/external-guides/pg-guide.md", message)

    def test_external_guide_message_omits_cache_path_when_absent(self) -> None:
        message = agent_router.build_external_guides_message(
            [
                (
                    {
                        "id": "pg-guide",
                        "summary": ["Use for schema review."],
                        "project_usage": ["Check before changing SQL conventions."],
                    },
                    "postgres",
                )
            ]
        )

        self.assertNotIn("cache path:", message)

    def test_external_guide_message_footer_uses_active_profile_researcher_label(self) -> None:
        with self.with_profile("default"):
            message_default = agent_router.build_external_guides_message(
                [
                    (
                        {
                            "id": "pg-guide",
                            "summary": ["s"],
                            "project_usage": ["u"],
                        },
                        "postgres",
                    )
                ]
            )

        with self.with_profile("codex-heavy"):
            message_codex_heavy = agent_router.build_external_guides_message(
                [
                    (
                        {
                            "id": "pg-guide",
                            "summary": ["s"],
                            "project_usage": ["u"],
                        },
                        "postgres",
                    )
                ]
            )

        self.assertIn("Gemini CLI", message_default)
        self.assertIn("Codex CLI", message_codex_heavy)
        self.assertNotIn("Gemini CLI", message_codex_heavy)

    def test_external_guide_message_footer_discourages_full_read_and_suggests_grep(self) -> None:
        message = agent_router.build_external_guides_message(
            [
                (
                    {
                        "id": "pg-guide",
                        "summary": ["s"],
                        "project_usage": ["u"],
                    },
                    "postgres",
                )
            ]
        )

        self.assertIn("Avoid", message)
        self.assertIn("Read tool", message)
        self.assertIn("Grep", message)
        self.assertIn("researcher", message)

    def test_find_external_guide_matches_only_runs_for_track_execution_prompts(self) -> None:
        with mock.patch.object(
            agent_router.external_guides,
            "find_relevant_guides_for_track_workflow",
        ) as find_guides:
            matches = agent_router.find_external_guide_matches("Please review postgres guidance")

        self.assertEqual(matches, [])
        find_guides.assert_not_called()

    def test_find_external_guide_matches_calls_external_guides_for_track_prompts(self) -> None:
        expected = [({"id": "pg-guide", "summary": [], "project_usage": []}, "postgres")]
        with mock.patch.object(
            agent_router.external_guides,
            "find_relevant_guides_for_track_workflow",
            return_value=expected,
        ) as find_guides:
            matches = agent_router.find_external_guide_matches("/track:plan postgres migration")

        self.assertEqual(matches, expected)
        find_guides.assert_called_once_with("/track:plan postgres migration")

    def test_workflow_trigger_does_not_match_specific_word_fragment(self) -> None:
        agent, trigger, is_multimodal = agent_router.detect_agent(
            "Please make this specific review tighter"
        )
        self.assertNotEqual(agent, "workflow")
        self.assertEqual((agent, trigger, is_multimodal), ("reviewer", "review", False))

    def test_workflow_trigger_does_not_match_tracking_word_fragment(self) -> None:
        agent, trigger, is_multimodal = agent_router.detect_agent(
            "We are tracking a bug in production"
        )
        self.assertNotEqual(agent, "workflow")
        self.assertEqual((agent, trigger, is_multimodal), ("debugger", "bug", False))

    def test_planner_design_beats_generic_track_workflow_hint(self) -> None:
        agent, trigger, is_multimodal = agent_router.detect_agent(
            "track の設計をレビューして"
        )
        self.assertEqual((agent, trigger, is_multimodal), ("planner", "設計", False))

    def test_researcher_beats_generic_spec_workflow_hint(self) -> None:
        agent, trigger, is_multimodal = agent_router.detect_agent(
            "spec を調べて設計方針を考えて"
        )
        self.assertEqual((agent, trigger, is_multimodal), ("researcher", "調べて", False))

    def test_short_japanese_implement_prompt_routes_to_implementer(self) -> None:
        agent, trigger, is_multimodal = agent_router.detect_agent("実装")
        self.assertEqual((agent, trigger, is_multimodal), ("implementer", "実装", False))

    def test_short_japanese_test_prompt_routes_to_implementer(self) -> None:
        agent, trigger, is_multimodal = agent_router.detect_agent("テスト")
        self.assertEqual((agent, trigger, is_multimodal), ("implementer", "テスト", False))

    def test_short_english_fix_test_prompt_routes_to_implementer(self) -> None:
        agent, trigger, is_multimodal = agent_router.detect_agent("fix test")
        self.assertEqual((agent, trigger, is_multimodal), ("implementer", "test", False))

    def test_main_emits_context_for_short_workflow_prompt(self) -> None:
        stdout = io.StringIO()
        with mock.patch.object(agent_router, "load_stdin_json", return_value={"prompt": "/guide:add"}):
            with redirect_stdout(stdout):
                with self.assertRaises(SystemExit) as exc:
                    agent_router.main()

        self.assertEqual(exc.exception.code, 0)
        self.assertIn(agent_router.WORKFLOW_PREFIX, stdout.getvalue())

    def test_planner_message_switches_to_claude_when_profile_changes(self) -> None:
        with self.with_profile("claude-heavy"):
            message = agent_router.build_capability_message("planner", "design")

        self.assertIn("Claude Code", message)
        self.assertIn("/track:plan <feature>", message)
        self.assertNotIn("codex exec", message)

    def test_researcher_message_switches_to_codex_when_profile_changes(self) -> None:
        with self.with_profile("codex-heavy"):
            message = agent_router.build_capability_message("researcher", "latest")

        self.assertIn("Codex CLI", message)
        self.assertIn("Research this Rust topic", message)
        self.assertNotIn("gemini -p", message)


if __name__ == "__main__":
    unittest.main()
