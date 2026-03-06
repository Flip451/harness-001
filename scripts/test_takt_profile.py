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

    def write_single_queue_task(
        self,
        root: Path,
        *,
        status: str = "pending",
        failure_streak: int | None = None,
    ) -> None:
        lines = [
            "tasks:",
            "  - worktree: true",
            "    piece: full-cycle",
            "    auto_pr: true",
            "    draft_pr: true",
            "    name: sample-queue-task",
            f"    status: {status}",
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
        if failure_streak is not None:
            lines.append(f"    agent_failure_streak: {failure_streak}")
        (root / ".takt" / "tasks.yaml").write_text(
            "\n".join(lines) + "\n",
            encoding="utf-8",
        )

    def test_default_host_values_follow_active_profile(self) -> None:
        self.assertEqual(takt_profile.host_provider(), "claude")
        self.assertEqual(takt_profile.host_model(), "claude-opus-4-6")
        self.assertEqual(takt_profile.host_label(), "Claude Code")

    def test_parse_loop_analysis_result_prefers_json_with_loop_detected(self) -> None:
        parsed = takt_profile.parse_loop_analysis_result(
            'preface {"note":"hello"} then {"loop_detected": true, "confidence": 0.9, "rationale": "loop"}'
        )

        self.assertEqual(parsed["decision"], takt_profile.LOOP_ANALYSIS_DECISION_LOOP)
        self.assertEqual(parsed["confidence"], 0.9)
        self.assertEqual(parsed["rationale"], "loop")

    def test_parse_loop_analysis_result_handles_braces_inside_json_strings(self) -> None:
        parsed = takt_profile.parse_loop_analysis_result(
            'prefix {"loop_detected": false, "confidence": 0.7, "rationale": "x { y"} suffix'
        )

        self.assertEqual(parsed["decision"], takt_profile.LOOP_ANALYSIS_DECISION_TRANSIENT)
        self.assertEqual(parsed["confidence"], 0.7)
        self.assertEqual(parsed["rationale"], "x { y")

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

            planner = (root / ".takt" / "runtime" / "personas" / "rust-planner.md").read_text(
                encoding="utf-8"
            )
            self.assertIn("# 実装計画:", planner)
            self.assertIn("flowchart TD", planner)
            self.assertIn("Do not use ASCII box art", planner)

            implementer = (root / ".takt" / "runtime" / "personas" / "rust-implementer.md").read_text(
                encoding="utf-8"
            )
            self.assertIn("cargo make tools-up", implementer)
            self.assertIn("Cargo.lock", implementer)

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

    def test_run_queue_returns_zero_when_no_pending_tasks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            self.copy_fixture_tree(root)

            with mock.patch.object(takt_profile, "project_root", return_value=root):
                with mock.patch("scripts.takt_profile.subprocess.call") as call:
                    code = takt_profile.run_queue()

            self.assertEqual(code, 0)
            call.assert_not_called()

    def test_run_queue_failure_increments_task_failure_streak(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            self.copy_fixture_tree(root)
            self.write_single_queue_task(root, failure_streak=1)

            stderr = io.StringIO()
            with mock.patch.object(takt_profile, "project_root", return_value=root):
                with mock.patch.object(takt_profile, "render_personas"):
                    with mock.patch.object(takt_profile, "circuit_breaker_failure_limit", return_value=3):
                        with mock.patch("scripts.takt_profile.subprocess.call", return_value=1):
                            with redirect_stderr(stderr):
                                code = takt_profile.run_queue()

            self.assertEqual(code, 1)
            tasks_text = (root / ".takt" / "tasks.yaml").read_text(encoding="utf-8")
            self.assertIn("status: pending", tasks_text)
            self.assertIn("agent_failure_streak:", tasks_text)
            parsed_tasks = takt_profile.parse_tasks_file(root)
            self.assertEqual(parsed_tasks[0]["agent_failure_streak"], "2")
            self.assertIn("takt queue task 'sample-queue-task' failed (2 consecutive failures).", stderr.getvalue())
            self.assertFalse((root / ".takt" / takt_profile.PENDING_HANDOFF_FILE).exists())

    def test_run_queue_limit_failure_stays_pending_when_analysis_is_not_loop(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            self.copy_fixture_tree(root)
            self.write_single_queue_task(root, failure_streak=2)

            stderr = io.StringIO()
            with mock.patch.object(takt_profile, "project_root", return_value=root):
                with mock.patch.object(takt_profile, "render_personas"):
                    with mock.patch(
                        "scripts.takt_profile.analyze_loop_with_researcher",
                        return_value={
                            "provider": "gemini",
                            "decision": takt_profile.LOOP_ANALYSIS_DECISION_TRANSIENT,
                            "confidence": 0.92,
                            "rationale": "Transient failure,\nnot an infinite loop.",
                        },
                    ):
                        with mock.patch.object(takt_profile, "circuit_breaker_failure_limit", return_value=3):
                            with mock.patch("scripts.takt_profile.subprocess.call", return_value=1):
                                with redirect_stderr(stderr):
                                    code = takt_profile.run_queue()

            self.assertEqual(code, 1)
            tasks_text = (root / ".takt" / "tasks.yaml").read_text(encoding="utf-8")
            self.assertIn("status: pending", tasks_text)
            self.assertIn("agent_failure_streak:", tasks_text)
            self.assertIn("agent_loop_analysis_provider: gemini", tasks_text)
            self.assertIn("agent_loop_analysis_decision: transient", tasks_text)
            parsed_tasks = takt_profile.parse_tasks_file(root)
            self.assertEqual(len(parsed_tasks), 1)
            self.assertEqual(parsed_tasks[0]["agent_failure_streak"], "3")
            self.assertEqual(parsed_tasks[0]["agent_loop_analysis_confidence"], "0.92")
            self.assertEqual(
                parsed_tasks[0]["agent_loop_analysis_rationale"],
                "Transient failure, not an infinite loop.",
            )
            self.assertFalse((root / ".takt" / takt_profile.PENDING_HANDOFF_FILE).exists())
            combined = stderr.getvalue()
            self.assertIn("Loop analysis via gemini: decision=transient, confidence=0.92", combined)
            self.assertIn("takt queue task 'sample-queue-task' failed (3 consecutive failures).", combined)

    def test_run_queue_blocks_task_when_analysis_detects_loop_and_writes_handoff(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            self.copy_fixture_tree(root)
            self.write_single_queue_task(root, failure_streak=2)

            stderr = io.StringIO()
            with mock.patch.object(takt_profile, "project_root", return_value=root):
                with mock.patch.object(takt_profile, "render_personas"):
                    with mock.patch(
                        "scripts.takt_profile.analyze_loop_with_researcher",
                        return_value={
                            "provider": "gemini",
                            "decision": takt_profile.LOOP_ANALYSIS_DECISION_LOOP,
                            "confidence": 0.95,
                            "rationale": "Same failure signature repeated with no progress.",
                        },
                    ):
                        with mock.patch.object(takt_profile, "circuit_breaker_failure_limit", return_value=3):
                            with mock.patch("scripts.takt_profile.subprocess.call", return_value=1):
                                with redirect_stderr(stderr):
                                    code = takt_profile.run_queue()

            self.assertEqual(code, 1)
            tasks_text = (root / ".takt" / "tasks.yaml").read_text(encoding="utf-8")
            self.assertIn("status: blocked", tasks_text)
            self.assertIn("agent_failure_streak:", tasks_text)
            self.assertIn("agent_circuit_breaker_blocked_at:", tasks_text)
            self.assertIn("agent_circuit_breaker_reason:", tasks_text)
            self.assertIn("agent_loop_analysis_decision: loop", tasks_text)
            parsed_tasks = takt_profile.parse_tasks_file(root)
            self.assertEqual(parsed_tasks[0]["agent_failure_streak"], "3")
            self.assertEqual(parsed_tasks[0]["agent_loop_analysis_confidence"], "0.95")
            handoff_file = root / ".takt" / takt_profile.PENDING_HANDOFF_FILE
            self.assertTrue(handoff_file.exists())
            handoff = handoff_file.read_text(encoding="utf-8")
            self.assertIn("# Takt Circuit Breaker Handoff", handoff)
            self.assertIn("status: blocked", handoff)
            self.assertIn("sample-queue-task", handoff)
            self.assertIn("loop_analysis_decision: loop", handoff)
            combined = stderr.getvalue()
            self.assertIn("Loop analysis via gemini: decision=loop, confidence=0.95", combined)
            self.assertIn(
                "Circuit breaker opened for 'sample-queue-task' after loop detection (3 consecutive failures).",
                combined,
            )
            self.assertIn("Generated human handoff: .takt/pending-handoff.md", combined)

    def test_run_queue_blocks_task_when_analysis_is_unknown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            self.copy_fixture_tree(root)
            self.write_single_queue_task(root, failure_streak=2)

            stderr = io.StringIO()
            with mock.patch.object(takt_profile, "project_root", return_value=root):
                with mock.patch.object(takt_profile, "render_personas"):
                    with mock.patch(
                        "scripts.takt_profile.analyze_loop_with_researcher",
                        return_value={
                            "provider": "gemini",
                            "decision": takt_profile.LOOP_ANALYSIS_DECISION_UNKNOWN,
                            "confidence": 0.0,
                            "rationale": "Researcher analysis timed out.",
                        },
                    ):
                        with mock.patch.object(takt_profile, "circuit_breaker_failure_limit", return_value=3):
                            with mock.patch("scripts.takt_profile.subprocess.call", return_value=1):
                                with redirect_stderr(stderr):
                                    code = takt_profile.run_queue()

            self.assertEqual(code, 1)
            tasks_text = (root / ".takt" / "tasks.yaml").read_text(encoding="utf-8")
            self.assertIn("status: blocked", tasks_text)
            self.assertIn("agent_loop_analysis_decision: unknown", tasks_text)
            parsed_tasks = takt_profile.parse_tasks_file(root)
            self.assertEqual(parsed_tasks[0]["agent_failure_streak"], "3")
            self.assertEqual(
                parsed_tasks[0]["agent_circuit_breaker_reason"],
                "Circuit breaker opened because loop analysis was inconclusive at the failure threshold.",
            )
            handoff_file = root / ".takt" / takt_profile.PENDING_HANDOFF_FILE
            self.assertTrue(handoff_file.exists())
            combined = stderr.getvalue()
            self.assertIn("Loop analysis via gemini: decision=unknown, confidence=0.00", combined)
            self.assertIn(
                "Circuit breaker opened for 'sample-queue-task' because loop analysis was inconclusive (3 consecutive failures).",
                combined,
            )
            self.assertIn("Generated human handoff: .takt/pending-handoff.md", combined)

    def test_run_queue_success_resets_task_failure_streak(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            self.copy_fixture_tree(root)
            self.write_single_queue_task(root, failure_streak=2)

            with mock.patch.object(takt_profile, "project_root", return_value=root):
                with mock.patch.object(takt_profile, "render_personas"):
                    with mock.patch("scripts.takt_profile.subprocess.call", return_value=0):
                        code = takt_profile.run_queue()

            self.assertEqual(code, 0)
            tasks_text = (root / ".takt" / "tasks.yaml").read_text(encoding="utf-8")
            self.assertIn("status: pending", tasks_text)
            self.assertIn("agent_failure_streak:", tasks_text)
            parsed_tasks = takt_profile.parse_tasks_file(root)
            self.assertEqual(parsed_tasks[0]["agent_failure_streak"], "0")

    def test_researcher_analysis_command_rejects_shell_redirect_examples(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            self.copy_fixture_tree(root)
            profiles = json.loads((root / ".claude" / "agent-profiles.json").read_text(encoding="utf-8"))
            profiles["providers"]["gemini"]["invoke_examples"]["researcher"] = (
                'gemini -p "Research: {task}" 2>/dev/null'
            )

            provider_name, command = takt_profile.researcher_analysis_command(
                "Research this failure",
                profiles,
                root=root,
            )

            self.assertEqual(provider_name, "gemini")
            self.assertEqual(command, [])

    def test_write_tasks_file_round_trips_yaml_sensitive_strings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            self.copy_fixture_tree(root)
            tasks = [
                {
                    "name": "sample-queue-task",
                    "status": "pending",
                    "slug": "sample-queue-task",
                    "summary": "sample queue task",
                    "task_dir": ".takt/tasks/20260304-164008-sample-queue-task",
                    "created_at": "2026-03-04T16:40:08.902Z",
                    "agent_loop_analysis_rationale": "Don't loop: same failure #123",
                    "agent_loop_analysis_provider": "'leading-quote",
                    "agent_loop_analysis_decision": '"leading-dquote',
                    "agent_loop_analysis_confidence": "'both'",
                    "agent_circuit_breaker_reason": "line one\nline two",
                }
            ]

            takt_profile.write_tasks_file(tasks, root)

            tasks_text = (root / ".takt" / "tasks.yaml").read_text(encoding="utf-8")
            self.assertIn("created_at: 2026-03-04T16:40:08.902Z", tasks_text)
            self.assertIn("agent_loop_analysis_rationale:", tasks_text)
            self.assertIn("agent_loop_analysis_provider:", tasks_text)
            self.assertIn("agent_loop_analysis_decision:", tasks_text)
            self.assertIn("agent_loop_analysis_confidence:", tasks_text)
            self.assertIn("agent_circuit_breaker_reason: |-", tasks_text)
            self.assertIn("  line one", tasks_text)
            self.assertIn("  line two", tasks_text)

            parsed_tasks = takt_profile.parse_tasks_file(root)
            self.assertEqual(parsed_tasks[0]["created_at"], "2026-03-04T16:40:08.902Z")
            self.assertEqual(parsed_tasks[0]["agent_loop_analysis_rationale"], "Don't loop: same failure #123")
            self.assertEqual(parsed_tasks[0]["agent_loop_analysis_provider"], "'leading-quote")
            self.assertEqual(parsed_tasks[0]["agent_loop_analysis_decision"], '"leading-dquote')
            self.assertEqual(parsed_tasks[0]["agent_loop_analysis_confidence"], "'both'")
            self.assertEqual(parsed_tasks[0]["agent_circuit_breaker_reason"], "line one\nline two")

    def test_parse_tasks_file_accepts_block_scalar_yaml(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            self.copy_fixture_tree(root)
            (root / ".takt" / "tasks.yaml").write_text(
                "\n".join(
                    [
                        "tasks:",
                        "  - name: sample-queue-task",
                        "    status: pending",
                        "    summary: |-",
                        "      line one",
                        "      line two",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )

            parsed_tasks = takt_profile.parse_tasks_file(root)

            self.assertEqual(len(parsed_tasks), 1)
            self.assertEqual(parsed_tasks[0]["summary"], "line one\nline two")

    def test_parse_tasks_file_wraps_yaml_parse_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            self.copy_fixture_tree(root)
            (root / ".takt" / "tasks.yaml").write_text(
                "\n".join(
                    [
                        "tasks:",
                        "  - name: sample-queue-task",
                        "    summary: bad: [",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, r"Failed to parse .*tasks\.yaml"):
                takt_profile.parse_tasks_file(root)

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
