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

    def test_block_direct_git_ops_rejects_nested_shell_git_add(self) -> None:
        should_block, message = block_direct_git_ops.check_command("bash -lc 'git add src/lib.rs'")
        self.assertTrue(should_block)
        self.assertEqual(message, block_direct_git_ops.GIT_ADD_MESSAGE)

    def test_block_direct_git_ops_rejects_nested_shell_git_commit(self) -> None:
        should_block, message = block_direct_git_ops.check_command('sh -c "git commit -m test"')
        self.assertTrue(should_block)
        self.assertEqual(message, block_direct_git_ops.GIT_COMMIT_MESSAGE)

    def test_block_direct_git_ops_does_not_block_echoed_git_text(self) -> None:
        should_block, message = block_direct_git_ops.check_command('bash -lc "echo git add src/lib.rs"')
        self.assertFalse(should_block)
        self.assertEqual(message, "")


if __name__ == "__main__":
    unittest.main()
