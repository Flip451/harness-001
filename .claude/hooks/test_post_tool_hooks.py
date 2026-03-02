import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from test_helpers import load_hook_module


shared = load_hook_module("_shared")
post_test_analysis = load_hook_module("post-test-analysis")
error_to_codex = load_hook_module("error-to-codex")
post_implementation_review = load_hook_module("post-implementation-review")
check_codex_after_plan = load_hook_module("check-codex-after-plan")
lint_on_save = load_hook_module("lint-on-save")


class PostToolHooksTest(unittest.TestCase):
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
        self.assertIn(post_test_analysis.DEBUG_PREFIX, output)
        self.assertIn(
            post_test_analysis.build_debug_message("Rust compiler error (with error code)"),
            output,
        )

    def test_error_to_codex_reads_stderr(self) -> None:
        data = {
            "tool_name": "Bash",
            "tool_input": {"command": "cargo check"},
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
        self.assertIn(check_codex_after_plan.DESIGN_REVIEW_PREFIX, output)
        self.assertIn(check_codex_after_plan.DESIGN_REVIEW_MESSAGE, output)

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


if __name__ == "__main__":
    unittest.main()
