import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from test_helpers import load_hook_module, write_agent_profiles


shared = load_hook_module("_shared")
post_test_analysis = load_hook_module("post-test-analysis")
error_to_codex = load_hook_module("error-to-codex")
post_implementation_review = load_hook_module("post-implementation-review")
check_codex_after_plan = load_hook_module("check-codex-after-plan")
lint_on_save = load_hook_module("lint-on-save")


class PostToolHooksTest(unittest.TestCase):
    def with_profile(self, active_profile: str, mutator=None):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        config_path = write_agent_profiles(Path(temp_dir.name) / "agent-profiles.json", active_profile, mutator)
        return mock.patch.dict(os.environ, {"CLAUDE_AGENT_PROFILES_PATH": str(config_path)})

    def test_post_test_analysis_targets_ci_related_commands(self) -> None:
        self.assertTrue(post_test_analysis.is_test_or_build_command("cargo make ci"))
        self.assertTrue(post_test_analysis.is_test_or_build_command("cargo build --workspace"))

    def test_error_to_codex_skips_commands_handled_by_post_test_analysis(self) -> None:
        self.assertTrue(error_to_codex.should_ignore_command("cargo test --workspace"))
        self.assertTrue(error_to_codex.should_ignore_command("cargo   test   --workspace"))
        self.assertTrue(error_to_codex.should_ignore_command("cargo make ci"))
        self.assertFalse(error_to_codex.should_ignore_command("python3 scripts/report.py"))

    def test_error_to_codex_skips_git_show_and_notes(self) -> None:
        self.assertTrue(error_to_codex.should_ignore_command("git show e564aef"))
        self.assertTrue(error_to_codex.should_ignore_command("git notes show HEAD"))
        self.assertTrue(error_to_codex.should_ignore_command("git notes list"))

    def test_error_to_codex_ignores_only_active_provider_commands(self) -> None:
        def mutator(profiles: dict) -> None:
            profiles["providers"]["inactive"] = {
                "label": "Inactive CLI",
                "supported_capabilities": ["debugger"],
                "invoke_examples": {
                    "debugger": "inactivecli debug \"{task}\"",
                },
            }

        with self.with_profile("default", mutator):
            self.assertFalse(error_to_codex.should_ignore_command("inactivecli debug issue"))
            self.assertTrue(error_to_codex.should_ignore_command("codex exec --model gpt-5.3-codex"))

    def test_error_to_codex_does_not_detect_errors_in_clean_output(self) -> None:
        self.assertEqual(error_to_codex.detect_errors("Build succeeded. 3 tests passed."), [])

    def test_error_to_codex_includes_rust_context_for_borrow_errors(self) -> None:
        message = error_to_codex.build_error_message(1, "error[E0502]: cannot borrow `x` as mutable")
        self.assertIn("compile/borrow", message)

    def test_error_to_codex_omits_rust_context_for_generic_errors(self) -> None:
        message = error_to_codex.build_error_message(1, "FAILED: some process exited with code 1")
        self.assertNotIn("compile/borrow", message)

    def test_post_test_analysis_reads_stderr(self) -> None:
        data = {
            "tool_name": "Bash",
            "tool_input": {"command": "cargo test --workspace"},
            "tool_response": {"stderr": "error[E0382]: use of moved value\nthread 'x' panicked"},
        }

        stdout = io.StringIO()
        with mock.patch.object(post_test_analysis, "load_stdin_json", return_value=data):
            with redirect_stdout(stdout):
                with self.assertRaises(SystemExit) as exc:
                    post_test_analysis.main()

        output = stdout.getvalue()
        self.assertEqual(exc.exception.code, 0)
        payload = json.loads(output)
        message = payload["hookSpecificOutput"]["additionalContext"]
        self.assertIn(post_test_analysis.DEBUG_PREFIX, message)
        self.assertIn(
            post_test_analysis.build_debug_message("Rust compiler error (with error code)"),
            message,
        )

    def test_error_to_codex_reads_stderr(self) -> None:
        data = {
            "tool_name": "Bash",
            "tool_input": {"command": "./scripts/custom-rust-check.sh"},
            "tool_response": {"stderr": "error[E0502]: cannot borrow `x` as mutable"},
        }

        stdout = io.StringIO()
        with mock.patch.object(error_to_codex, "load_stdin_json", return_value=data):
            with redirect_stdout(stdout):
                with self.assertRaises(SystemExit) as exc:
                    error_to_codex.main()

        output = stdout.getvalue()
        self.assertEqual(exc.exception.code, 0)
        self.assertIn(error_to_codex.ERROR_PREFIX, output)
        self.assertIn(error_to_codex.RUST_CONTEXT.strip(), output)

    def test_check_codex_after_plan_reads_content_blocks(self) -> None:
        tool_input = {
            "prompt": "Create implementation plan for this feature",
            "description": "track:plan for onboarding",
        }
        tool_response = {
            "content": [
                {"type": "text", "text": "Updated plan.md with implementation plan"},
                {"type": "text", "text": "Also touched spec.md"},
            ]
        }

        self.assertTrue(check_codex_after_plan.looks_like_plan_task(tool_input, tool_response))

    def test_check_codex_after_plan_reads_result_blocks(self) -> None:
        tool_input = {
            "prompt": "Write a spec and plan",
            "description": "architecture planning task",
        }
        tool_response = {
            "result": [
                {"type": "text", "text": "Created spec.md"},
                {"type": "text", "text": "Added implementation plan"},
            ]
        }

        self.assertTrue(check_codex_after_plan.looks_like_plan_task(tool_input, tool_response))

    def test_check_codex_after_plan_uses_constant_message(self) -> None:
        data = {
            "tool_name": "Task",
            "tool_input": {
                "prompt": "Create implementation plan",
                "description": "track:plan for service refactor",
            },
            "tool_response": {"content": "Updated plan.md with implementation plan"},
        }

        stdout = io.StringIO()
        with mock.patch.object(check_codex_after_plan, "load_stdin_json", return_value=data):
            with redirect_stdout(stdout):
                with self.assertRaises(SystemExit) as exc:
                    check_codex_after_plan.main()

        output = stdout.getvalue()
        self.assertEqual(exc.exception.code, 0)
        payload = json.loads(output)
        message = payload["hookSpecificOutput"]["additionalContext"]
        self.assertIn(check_codex_after_plan.DESIGN_REVIEW_PREFIX, message)
        self.assertEqual(check_codex_after_plan.build_design_review_message(), message)

    def test_post_implementation_review_counts_structured_new_string(self) -> None:
        content = shared.tool_input_text(
            {
                "new_string": [
                    {"type": "text", "text": "fn a() {}\n\n// comment\nfn b() {}"},
                ]
            },
            "content",
            "new_string",
        )

        self.assertEqual(post_implementation_review.count_lines(content), 2)

    def test_post_implementation_review_resets_state_for_new_session(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            state_file = Path(tmp_dir) / "post-implementation-review-state.json"
            state_file.write_text(
                json.dumps(
                    {
                        "session_marker": "ppid:old",
                        "files_changed": ["a.rs"],
                        "total_lines": 120,
                        "review_suggested": True,
                    }
                ),
                encoding="utf-8",
            )

            with mock.patch.object(post_implementation_review, "get_state_file", return_value=str(state_file)):
                with mock.patch.object(post_implementation_review, "current_session_marker", return_value="ppid:new"):
                    state = post_implementation_review.load_state()

        self.assertEqual(state["session_marker"], "ppid:new")
        self.assertEqual(state["files_changed"], [])
        self.assertEqual(state["total_lines"], 0)
        self.assertFalse(state["review_suggested"])

    def test_post_test_analysis_message_can_switch_debugger_provider(self) -> None:
        def mutator(profiles: dict) -> None:
            profiles["profiles"]["default"]["debugger"] = "claude"
            profiles["providers"]["claude"]["invoke_examples"]["debugger"] = "/track:review"

        with self.with_profile("default", mutator):
            message = post_test_analysis.build_debug_message("Rust compiler error (with error code)")

        self.assertIn("Claude Code", message)
        self.assertIn("/track:review", message)
        self.assertNotIn("codex exec", message)

    def test_check_codex_after_plan_message_can_switch_reviewer_provider(self) -> None:
        with self.with_profile("claude-heavy"):
            message = check_codex_after_plan.build_design_review_message()

        self.assertIn("Claude Code", message)
        self.assertIn("/track:review", message)
        self.assertNotIn("codex exec", message)

    def test_post_implementation_review_message_can_switch_reviewer_provider(self) -> None:
        with self.with_profile("claude-heavy"):
            message = post_implementation_review.build_review_message("3 Rust files modified")

        self.assertIn("Claude Code", message)
        self.assertIn("/track:review", message)
        self.assertNotIn("codex exec", message)

    def test_lint_on_save_uses_constant_message(self) -> None:
        message = lint_on_save.build_lint_message(
            "libs/domain/src/lib.rs",
            ["rustfmt failed: broken", "clippy: warning"],
        )
        self.assertEqual(
            message,
            "[lint-on-save] Issues in libs/domain/src/lib.rs: rustfmt failed: broken | clippy: warning "
            "Run `cargo make clippy` for full details.",
        )

    def test_lint_on_save_builds_standard_hook_output(self) -> None:
        output = lint_on_save.build_hook_output("message")
        self.assertIn('"hookEventName": "PostToolUse"', output)
        self.assertIn('"additionalContext": "message"', output)

    def test_lint_on_save_get_file_path_reads_tool_input_once(self) -> None:
        file_path = lint_on_save.get_file_path({"tool_input": {"file_path": "/tmp/main.rs"}})
        self.assertEqual(file_path, "/tmp/main.rs")

    def test_lint_on_save_detects_paths_inside_project_root(self) -> None:
        self.assertTrue(lint_on_save.is_path_in_project("/repo/libs/domain/src/lib.rs", "/repo"))
        self.assertFalse(lint_on_save.is_path_in_project("/tmp/outside.rs", "/repo"))

    def test_lint_on_save_ignores_non_edit_write_tools(self) -> None:
        data = {"tool_name": "Bash", "tool_input": {"file_path": "/repo/libs/domain/src/lib.rs"}}

        with mock.patch.dict(lint_on_save.os.environ, {}, clear=True):
            with mock.patch.object(lint_on_save, "load_stdin_json", return_value=data):
                with self.assertRaises(SystemExit) as exc:
                    lint_on_save.main()

        self.assertEqual(exc.exception.code, 0)

    def test_lint_on_save_emits_post_tool_use_output(self) -> None:
        data = {"tool_name": "Edit", "tool_input": {"file_path": "/repo/libs/domain/src/lib.rs"}}

        stdout = io.StringIO()
        with mock.patch.dict(lint_on_save.os.environ, {}, clear=True):
            with mock.patch.object(lint_on_save, "load_stdin_json", return_value=data):
                with mock.patch.object(lint_on_save, "project_dir", return_value="/repo"):
                    with mock.patch.object(lint_on_save, "is_daemon_running", return_value=True):
                        with mock.patch.object(lint_on_save, "find_cargo_manifest", return_value="/repo/libs/domain"):
                            with mock.patch.object(
                                lint_on_save,
                                "run_in_daemon",
                                side_effect=[
                                    (1, "", "broken format"),
                                    (0, "", ""),
                                ],
                            ):
                                with redirect_stdout(stdout):
                                    with self.assertRaises(SystemExit) as exc:
                                        lint_on_save.main()

        output = stdout.getvalue()
        self.assertEqual(exc.exception.code, 0)
        self.assertIn('"hookEventName": "PostToolUse"', output)
        self.assertIn("[lint-on-save] Issues in libs/domain/src/lib.rs", output)

    def test_lint_on_save_skips_files_outside_project_root(self) -> None:
        data = {"tool_name": "Edit", "tool_input": {"file_path": "/tmp/outside.rs"}}

        with mock.patch.dict(lint_on_save.os.environ, {}, clear=True):
            with mock.patch.object(lint_on_save, "load_stdin_json", return_value=data):
                with mock.patch.object(lint_on_save, "project_dir", return_value="/repo"):
                    with mock.patch.object(lint_on_save, "is_daemon_running", return_value=True):
                        with mock.patch.object(lint_on_save, "run_in_daemon") as run_in_daemon:
                            with self.assertRaises(SystemExit) as exc:
                                lint_on_save.main()

        self.assertEqual(exc.exception.code, 0)
        run_in_daemon.assert_not_called()


if __name__ == "__main__":
    unittest.main()
