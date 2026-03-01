#!/usr/bin/env python3
"""
PreToolUse hook: Block direct git add and git commit commands.
"""

import json
import re
import sys

from _shared import load_stdin_json, print_hook_error, tool_input

GIT_ADD_PATTERN = re.compile(
    r"(?:^|[;&|()\s])"
    r"(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)*"
    r"git\b(?:\s+-[A-Za-z][^\s]*)*(?:\s+--[^\s]+(?:=\S+)?)*(?:\s+-c\s+\S+)*"
    r"\s+add\b",
    re.IGNORECASE,
)

GIT_COMMIT_PATTERN = re.compile(
    r"(?:^|[;&|()\s])"
    r"(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)*"
    r"git\b(?:\s+-[A-Za-z][^\s]*)*(?:\s+--[^\s]+(?:=\S+)?)*(?:\s+-c\s+\S+)*"
    r"\s+commit\b",
    re.IGNORECASE,
)


def _strip_quoted(command: str) -> str:
    command = re.sub(r'"[^"\\]*(?:\\.[^"\\]*)*"', '""', command)
    command = re.sub(r"'[^'\\]*(?:\\.[^'\\]*)*'", "''", command)
    return command


def check_command(command: str) -> tuple[bool, str]:
    if not command:
        return False, ""

    sanitized = _strip_quoted(command)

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
        data = load_stdin_json()
        if data.get("tool_name", "") != "Bash":
            sys.exit(0)

        command = tool_input(data).get("command", "")
        should_block, message = check_command(command)
        if not should_block:
            sys.exit(0)

        print(message)
        sys.exit(2)

    except Exception as err:
        print_hook_error(err)
        sys.exit(0)


if __name__ == "__main__":
    main()
