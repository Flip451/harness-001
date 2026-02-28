#!/usr/bin/env python3
"""
PreToolUse hook: Block direct git add and git commit commands.

Policy:
- Disallow direct `git add` — use `cargo make add` instead.
- Disallow direct `git commit` — use `cargo make commit` instead.

By routing both operations through cargo-make:
- `cargo make add` provides a controlled staging path.
- `cargo make commit` enforces CI/guardrails before committing.
"""

import json
import re
import sys

# Match direct git add anywhere in the command — including after xargs, env, etc.
# `(?:^|[;&|()\s])` extends the original [;&|()] to include whitespace so that
# "xargs git add" and "env VAR=x git add" are caught as well.
GIT_ADD_PATTERN = re.compile(
    r"(?:^|[;&|()\s])"
    r"(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)*"
    r"git\b(?:\s+-[A-Za-z][^\s]*)*(?:\s+--[^\s]+(?:=\S+)?)*(?:\s+-c\s+\S+)*"
    r"\s+add\b",
    re.IGNORECASE,
)

# Match direct git commit anywhere in the command.
GIT_COMMIT_PATTERN = re.compile(
    r"(?:^|[;&|()\s])"
    r"(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)*"
    r"git\b(?:\s+-[A-Za-z][^\s]*)*(?:\s+--[^\s]+(?:=\S+)?)*(?:\s+-c\s+\S+)*"
    r"\s+commit\b",
    re.IGNORECASE,
)


def _strip_quoted(command: str) -> str:
    """Replace quoted string contents with empty quotes.

    Prevents false positives when commit messages contain the words
    'git add' or 'git commit', e.g.:
        cargo make commit -m "fix: resolve git add regression"
    becomes:
        cargo make commit -m ""
    """
    command = re.sub(r'"[^"\\]*(?:\\.[^"\\]*)*"', '""', command)
    command = re.sub(r"'[^'\\]*(?:\\.[^'\\]*)*'", "''", command)
    return command


def check_command(command: str) -> tuple[bool, str]:
    """Return (should_block, reason_message)."""
    if not command:
        return False, ""

    # Strip quoted strings before pattern matching to avoid false positives.
    sanitized = _strip_quoted(command)

    # Note: no early-return for "cargo make add/commit" here.
    # Those strings do not contain "git add" or "git commit" tokens, so they
    # never match the patterns below. An early-return would create a bypass:
    #   cargo make add -A && git commit -m "..."  ← must still be blocked.

    if GIT_COMMIT_PATTERN.search(sanitized):
        return True, (
            "[Git Policy] Direct `git commit` is blocked.\n"
            "Run `cargo make commit` so CI/guardrails run first."
        )

    if GIT_ADD_PATTERN.search(sanitized):
        return True, (
            "[Git Policy] Direct `git add` is blocked.\n"
            "Run `cargo make add <files>` instead."
        )

    return False, ""


def main() -> None:
    try:
        data = json.load(sys.stdin)
        tool_name = data.get("tool_name", "")

        if tool_name != "Bash":
            sys.exit(0)

        tool_input = data.get("tool_input", {})
        command = tool_input.get("command", "")

        should_block, message = check_command(command)
        if not should_block:
            sys.exit(0)

        # Exit code 2 signals a hard block to Claude Code CLI.
        print(message)
        sys.exit(2)

    except Exception as e:
        # Fail-open to avoid breaking unrelated workflows due to hook bugs.
        print(f"Hook error: {e}", file=sys.stderr)
        sys.exit(0)


if __name__ == "__main__":
    main()
