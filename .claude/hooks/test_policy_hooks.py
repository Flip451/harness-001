import unittest

from test_helpers import load_hook_module


block_direct_git_ops = load_hook_module("block-direct-git-ops")


class PolicyHooksTest(unittest.TestCase):
    def test_block_direct_git_ops_uses_constant_messages(self) -> None:
        should_block, message = block_direct_git_ops.check_command("git commit -m test")
        self.assertTrue(should_block)
        self.assertEqual(message, block_direct_git_ops.GIT_COMMIT_MESSAGE)

        should_block, message = block_direct_git_ops.check_command("git add src/lib.rs")
        self.assertTrue(should_block)
        self.assertEqual(message, block_direct_git_ops.GIT_ADD_MESSAGE)

        should_block, message = block_direct_git_ops.check_command("git branch -d old-branch")
        self.assertTrue(should_block)
        self.assertEqual(message, block_direct_git_ops.GIT_BRANCH_DELETE_MESSAGE)

    def test_block_direct_git_ops_rejects_nested_shell_git_add(self) -> None:
        should_block, message = block_direct_git_ops.check_command("bash -lc 'git add src/lib.rs'")
        self.assertTrue(should_block)
        self.assertEqual(message, block_direct_git_ops.GIT_ADD_MESSAGE)

    def test_block_direct_git_ops_rejects_nested_shell_git_commit(self) -> None:
        should_block, message = block_direct_git_ops.check_command('sh -c "git commit -m test"')
        self.assertTrue(should_block)
        self.assertEqual(message, block_direct_git_ops.GIT_COMMIT_MESSAGE)

    def test_block_direct_git_ops_rejects_find_exec_git_commit(self) -> None:
        should_block, message = block_direct_git_ops.check_command("find . -exec git commit -m test \\;")
        self.assertTrue(should_block)
        self.assertEqual(message, block_direct_git_ops.GIT_COMMIT_MESSAGE)

    def test_block_direct_git_ops_rejects_python_os_system_git_commit(self) -> None:
        should_block, message = block_direct_git_ops.check_command(
            'python3 -c "import os; os.system(\'git commit -m test\')"'
        )
        self.assertTrue(should_block)
        self.assertEqual(message, block_direct_git_ops.GIT_COMMIT_MESSAGE)

    def test_block_direct_git_ops_rejects_python_subprocess_git_add(self) -> None:
        should_block, message = block_direct_git_ops.check_command(
            'python3 -c "import subprocess; subprocess.run([\'git\', \'add\', \'src/lib.rs\'])"'
        )
        self.assertTrue(should_block)
        self.assertEqual(message, block_direct_git_ops.GIT_ADD_MESSAGE)

    def test_block_direct_git_ops_rejects_absolute_path_python_subprocess_git_commit(self) -> None:
        # Absolute path binary in list: subprocess.run(["/usr/bin/git", "commit", ...])
        should_block, message = block_direct_git_ops.check_command(
            'python3 -c "import subprocess; subprocess.run([\'/usr/bin/git\', \'commit\', \'-m\', \'msg\'])"'
        )
        self.assertTrue(should_block)
        self.assertEqual(message, block_direct_git_ops.GIT_COMMIT_MESSAGE)

    def test_block_direct_git_ops_rejects_absolute_path_python_subprocess_git_add(self) -> None:
        should_block, message = block_direct_git_ops.check_command(
            'python3 -c "import subprocess; subprocess.run([\'/usr/bin/git\', \'add\', \'src/lib.rs\'])"'
        )
        self.assertTrue(should_block)
        self.assertEqual(message, block_direct_git_ops.GIT_ADD_MESSAGE)

    def test_block_direct_git_ops_does_not_block_absolute_path_python_subprocess_git_status(self) -> None:
        # git status via absolute path must not be blocked.
        should_block, _ = block_direct_git_ops.check_command(
            'python3 -c "import subprocess; subprocess.run([\'/usr/bin/git\', \'status\'])"'
        )
        self.assertFalse(should_block)

    def test_block_direct_git_ops_does_not_block_echoed_git_text(self) -> None:
        should_block, message = block_direct_git_ops.check_command('bash -lc "echo git add src/lib.rs"')
        self.assertFalse(should_block)
        self.assertEqual(message, "")

    def test_block_direct_git_ops_does_not_crash_on_shell_flag_without_argument(self) -> None:
        # "bash -c" with no trailing command must not raise IndexError
        should_block, message = block_direct_git_ops.check_command("bash -c")
        self.assertFalse(should_block)
        self.assertEqual(message, "")

    def test_block_direct_git_ops_rejects_direct_and_and_chained_commit(self) -> None:
        should_block, message = block_direct_git_ops.check_command("git status && git commit -m test")
        self.assertTrue(should_block)
        self.assertEqual(message, block_direct_git_ops.GIT_COMMIT_MESSAGE)

    def test_block_direct_git_ops_rejects_direct_and_and_chained_add(self) -> None:
        should_block, message = block_direct_git_ops.check_command("git diff HEAD || git add src/lib.rs")
        self.assertTrue(should_block)
        self.assertEqual(message, block_direct_git_ops.GIT_ADD_MESSAGE)

    def test_block_direct_git_ops_rejects_newline_chained_commit(self) -> None:
        should_block, message = block_direct_git_ops.check_command("git status\ngit commit -m test")
        self.assertTrue(should_block)
        self.assertEqual(message, block_direct_git_ops.GIT_COMMIT_MESSAGE)

    def test_block_direct_git_ops_rejects_newline_chained_add(self) -> None:
        should_block, message = block_direct_git_ops.check_command("git status\ngit add src/lib.rs")
        self.assertTrue(should_block)
        self.assertEqual(message, block_direct_git_ops.GIT_ADD_MESSAGE)

    def test_block_direct_git_ops_rejects_background_chained_commit(self) -> None:
        should_block, message = block_direct_git_ops.check_command("git status & git commit -m test")
        self.assertTrue(should_block)
        self.assertEqual(message, block_direct_git_ops.GIT_COMMIT_MESSAGE)

    def test_block_direct_git_ops_rejects_backtick_command_substitution_commit(self) -> None:
        should_block, message = block_direct_git_ops.check_command("echo `git commit -m test`")
        self.assertTrue(should_block)
        self.assertEqual(message, block_direct_git_ops.GIT_COMMIT_MESSAGE)

    def test_block_direct_git_ops_rejects_backtick_command_substitution_add(self) -> None:
        should_block, message = block_direct_git_ops.check_command("echo `git add src/lib.rs`")
        self.assertTrue(should_block)
        self.assertEqual(message, block_direct_git_ops.GIT_ADD_MESSAGE)

    def test_block_direct_git_ops_rejects_dollar_paren_command_substitution_commit(self) -> None:
        should_block, message = block_direct_git_ops.check_command('printf "%s" "$(git commit -m test)"')
        self.assertTrue(should_block)
        self.assertEqual(message, block_direct_git_ops.GIT_COMMIT_MESSAGE)

    def test_block_direct_git_ops_allows_chained_read_only_git_commands(self) -> None:
        should_block, message = block_direct_git_ops.check_command("git status && git diff HEAD")
        self.assertFalse(should_block)
        self.assertEqual(message, "")

    def test_block_direct_git_ops_does_not_block_read_only_git_commands(self) -> None:
        for cmd in ["git status", "git diff HEAD", "git log --oneline"]:
            should_block, _ = block_direct_git_ops.check_command(cmd)
            self.assertFalse(should_block, f"should not block: {cmd}")

    def test_block_direct_git_ops_allows_git_branch_create_and_rename(self) -> None:
        for cmd in ["git branch feature/new-api", "git branch -m feature/old feature/new", "git branch -M main trunk"]:
            should_block, message = block_direct_git_ops.check_command(cmd)
            self.assertFalse(should_block, f"should not block: {cmd}")
            self.assertEqual(message, "")

    def test_block_direct_git_ops_allows_exact_wrapper_paths(self) -> None:
        for cmd in [
            "cargo make add-all",
            "cargo make add-pending-paths",
            "cargo make track-add-paths",
            "cargo make commit-pending-message",
            "cargo make track-commit-message",
            "cargo make note-pending",
            "cargo make track-note",
        ]:
            should_block, message = block_direct_git_ops.check_command(cmd)
            self.assertFalse(should_block, f"should not block: {cmd}")
            self.assertEqual(message, "")

    def test_block_direct_git_ops_exposes_constants_checked_by_orchestra_guardrails(self) -> None:
        # verify_orchestra_guardrails.py checks these markers as proof that the blocking
        # mechanism is in place. This test ensures those symbols still exist and contain
        # meaningful content so a rename does not silently break CI.
        self.assertIn("git add", block_direct_git_ops.GIT_ADD_MESSAGE.lower())
        self.assertIn("git commit", block_direct_git_ops.GIT_COMMIT_MESSAGE.lower())
        self.assertIn("git branch", block_direct_git_ops.GIT_BRANCH_DELETE_MESSAGE.lower())


if __name__ == "__main__":
    unittest.main()
