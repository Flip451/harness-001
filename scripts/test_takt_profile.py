import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import scripts.takt_profile as takt_profile


PROJECT_ROOT = Path(__file__).resolve().parent.parent


class TaktProfileTest(unittest.TestCase):
    def copy_fixture_tree(self, root: Path, active_profile: str = "default") -> None:
        hooks_dir = root / ".claude" / "hooks"
        hooks_dir.mkdir(parents=True, exist_ok=True)
        (hooks_dir / "_agent_profiles.py").write_text(
            (PROJECT_ROOT / ".claude" / "hooks" / "_agent_profiles.py").read_text(encoding="utf-8"),
            encoding="utf-8",
        )

        profiles = json.loads((PROJECT_ROOT / ".claude" / "agent-profiles.json").read_text(encoding="utf-8"))
        profiles["active_profile"] = active_profile
        (root / ".claude" / "agent-profiles.json").parent.mkdir(parents=True, exist_ok=True)
        (root / ".claude" / "agent-profiles.json").write_text(
            json.dumps(profiles),
            encoding="utf-8",
        )

        source_personas = PROJECT_ROOT / ".takt" / "personas"
        target_personas = root / ".takt" / "personas"
        target_personas.mkdir(parents=True, exist_ok=True)
        for source_path in source_personas.glob("*.md"):
            (target_personas / source_path.name).write_text(
                source_path.read_text(encoding="utf-8"),
                encoding="utf-8",
            )
        (root / ".takt" / "tasks.yaml").write_text("tasks: []\n", encoding="utf-8")

    def test_default_host_values_follow_active_profile(self) -> None:
        self.assertEqual(takt_profile.host_provider(), "claude")
        self.assertEqual(takt_profile.host_model(), "claude-opus-4-6")
        self.assertEqual(takt_profile.host_label(), "Claude Code")

    def test_render_personas_replaces_profile_placeholders(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            self.copy_fixture_tree(root)

            written = []
            with mock.patch.object(takt_profile, "project_root", return_value=root):
                written = takt_profile.render_personas()

            self.assertTrue(written)
            debugger = (root / ".takt" / "runtime" / "personas" / "rust-debugger.md").read_text(
                encoding="utf-8"
            )
            self.assertIn("Codex CLI", debugger)
            self.assertIn("Gemini CLI", debugger)
            self.assertIn("claude-opus-4-6", debugger)
            self.assertNotIn("{{", debugger)

            note_writer = (root / ".takt" / "runtime" / "personas" / "note-writer.md").read_text(
                encoding="utf-8"
            )
            self.assertIn("structured git note", note_writer)
            self.assertNotIn("{{", note_writer)

    def test_codex_heavy_profile_changes_host_and_debugger_render(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            self.copy_fixture_tree(root, active_profile="codex-heavy")

            with mock.patch.object(takt_profile, "project_root", return_value=root):
                takt_profile.render_personas()
                provider = takt_profile.host_provider()
                model = takt_profile.host_model()

            self.assertEqual(provider, "codex")
            self.assertEqual(model, "gpt-5.3-codex")

            debugger = (root / ".takt" / "runtime" / "personas" / "rust-debugger.md").read_text(
                encoding="utf-8"
            )
            self.assertIn("This takt run is hosted by Codex CLI", debugger)
            self.assertIn("The active profile routes debugger work to Codex CLI", debugger)
            self.assertIn("external research to Codex CLI", debugger)

    def test_run_piece_invokes_takt_with_host_override(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            self.copy_fixture_tree(root)

            with mock.patch.object(takt_profile, "project_root", return_value=root):
                with mock.patch.object(takt_profile, "render_personas") as render_personas:
                    with mock.patch("scripts.takt_profile.subprocess.call", return_value=0) as call:
                        code = takt_profile.run_piece("full-cycle", "task summary")

            self.assertEqual(code, 0)
            render_personas.assert_called_once()
            call.assert_called_once_with(
                [
                    "takt",
                    "--provider",
                    "claude",
                    "--model",
                    "claude-opus-4-6",
                    "--piece",
                    "full-cycle",
                    "--task",
                    "task summary",
                    "--skip-git",
                    "--pipeline",
                ],
                cwd=root,
            )

    def test_add_task_snapshots_active_profile_onto_last_queue_entry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            self.copy_fixture_tree(root)

            def fake_call(command, cwd):
                self.assertEqual(command, ["takt", "add", "sample queue task"])
                self.assertEqual(cwd, root)
                (root / ".takt" / "tasks.yaml").write_text(
                    "\n".join(
                        [
                            "tasks:",
                            "  - worktree: true",
                            "    piece: full-cycle",
                            "    auto_pr: true",
                            "    draft_pr: true",
                            "    name: sample-queue-task",
                            "    status: pending",
                            "    slug: sample-queue-task",
                            "    summary: sample queue task",
                            "    task_dir: .takt/tasks/20260304-164008-sample-queue-task",
                            "    created_at: 2026-03-04T16:40:08.902Z",
                            "    started_at: null",
                            "    completed_at: null",
                            "    owner_pid: null",
                        ]
                    )
                    + "\n",
                    encoding="utf-8",
                )
                return 0

            with mock.patch.object(takt_profile, "project_root", return_value=root):
                with mock.patch("scripts.takt_profile.subprocess.call", side_effect=fake_call):
                    code = takt_profile.add_task("sample queue task")

            self.assertEqual(code, 0)
            tasks_text = (root / ".takt" / "tasks.yaml").read_text(encoding="utf-8")
            self.assertIn("agent_profile_name: default", tasks_text)
            self.assertIn("agent_planner: codex", tasks_text)
            self.assertIn("agent_researcher: gemini", tasks_text)
            self.assertIn("agent_takt_host_provider: claude", tasks_text)
            self.assertIn("agent_takt_host_model: claude-opus-4-6", tasks_text)

    def test_run_queue_uses_snapshotted_profile_when_current_profile_differs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            self.copy_fixture_tree(root, active_profile="codex-heavy")
            (root / ".takt" / "tasks.yaml").write_text(
                "\n".join(
                    [
                        "tasks:",
                        "  - worktree: true",
                        "    piece: full-cycle",
                        "    auto_pr: true",
                        "    draft_pr: true",
                        "    name: sample-queue-task",
                        "    status: pending",
                        "    slug: sample-queue-task",
                        "    summary: sample queue task",
                        "    task_dir: .takt/tasks/20260304-164008-sample-queue-task",
                        "    created_at: 2026-03-04T16:40:08.902Z",
                        "    started_at: null",
                        "    completed_at: null",
                        "    owner_pid: null",
                        "    agent_profile_name: default",
                        "    agent_profile_version: 1",
                        "    agent_orchestrator: claude",
                        "    agent_planner: codex",
                        "    agent_researcher: gemini",
                        "    agent_implementer: claude",
                        "    agent_reviewer: codex",
                        "    agent_debugger: codex",
                        "    agent_multimodal_reader: gemini",
                        "    agent_takt_host_provider: claude",
                        "    agent_takt_host_model: claude-opus-4-6",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )

            with mock.patch.object(takt_profile, "project_root", return_value=root):
                with mock.patch.object(takt_profile, "render_personas") as render_personas:
                    with mock.patch("scripts.takt_profile.subprocess.call", return_value=0) as call:
                        code = takt_profile.run_queue()

            self.assertEqual(code, 0)
            render_personas.assert_called_once()
            rendered_profiles = render_personas.call_args.kwargs["profiles"]
            self.assertEqual(rendered_profiles["active_profile"], "__takt_queue_snapshot__")
            self.assertEqual(
                rendered_profiles["profiles"]["__takt_queue_snapshot__"]["takt_host_provider"],
                "claude",
            )
            call.assert_called_once_with(
                [
                    "takt",
                    "--provider",
                    "claude",
                    "--model",
                    "claude-opus-4-6",
                    "run",
                ],
                cwd=root,
            )

    def test_run_queue_rejects_mixed_snapshots(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            self.copy_fixture_tree(root)
            (root / ".takt" / "tasks.yaml").write_text(
                "\n".join(
                    [
                        "tasks:",
                        "  - worktree: true",
                        "    piece: full-cycle",
                        "    auto_pr: true",
                        "    draft_pr: true",
                        "    name: task-a",
                        "    status: pending",
                        "    slug: task-a",
                        "    summary: task a",
                        "    task_dir: .takt/tasks/a",
                        "    created_at: 2026-03-04T16:40:08.902Z",
                        "    started_at: null",
                        "    completed_at: null",
                        "    owner_pid: null",
                        "    agent_profile_name: default",
                        "    agent_profile_version: 1",
                        "    agent_orchestrator: claude",
                        "    agent_planner: codex",
                        "    agent_researcher: gemini",
                        "    agent_implementer: claude",
                        "    agent_reviewer: codex",
                        "    agent_debugger: codex",
                        "    agent_multimodal_reader: gemini",
                        "    agent_takt_host_provider: claude",
                        "    agent_takt_host_model: claude-opus-4-6",
                        "  - worktree: true",
                        "    piece: full-cycle",
                        "    auto_pr: true",
                        "    draft_pr: true",
                        "    name: task-b",
                        "    status: pending",
                        "    slug: task-b",
                        "    summary: task b",
                        "    task_dir: .takt/tasks/b",
                        "    created_at: 2026-03-04T16:40:09.902Z",
                        "    started_at: null",
                        "    completed_at: null",
                        "    owner_pid: null",
                        "    agent_profile_name: codex-heavy",
                        "    agent_profile_version: 1",
                        "    agent_orchestrator: claude",
                        "    agent_planner: codex",
                        "    agent_researcher: codex",
                        "    agent_implementer: codex",
                        "    agent_reviewer: codex",
                        "    agent_debugger: codex",
                        "    agent_multimodal_reader: gemini",
                        "    agent_takt_host_provider: codex",
                        "    agent_takt_host_model: gpt-5.3-codex",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )

            with mock.patch.object(takt_profile, "project_root", return_value=root):
                with self.assertRaisesRegex(ValueError, "multiple agent profile snapshots"):
                    takt_profile.queue_profiles()

    def test_main_prints_host_provider(self) -> None:
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            code = takt_profile.main(["host-provider"])

        self.assertEqual(code, 0)
        self.assertEqual(stdout.getvalue().strip(), "claude")

    def test_main_returns_error_for_invalid_queue_snapshots(self) -> None:
        stderr = io.StringIO()
        with mock.patch.object(takt_profile, "run_queue", side_effect=ValueError("broken queue")):
            with redirect_stderr(stderr):
                code = takt_profile.main(["run-queue"])

        self.assertEqual(code, 1)
        self.assertEqual(stderr.getvalue().strip(), "broken queue")


if __name__ == "__main__":
    unittest.main()
