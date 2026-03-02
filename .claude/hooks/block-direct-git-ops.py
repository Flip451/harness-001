#!/usr/bin/env python3
"""
PreToolUse hook: Block direct git add and git commit commands.
"""

import json
import os
import re
import shlex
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

GIT_POLICY_PREFIX = "[Git Policy]"
GIT_COMMIT_MESSAGE = (
    f"{GIT_POLICY_PREFIX} Direct `git commit` is blocked.\n"
    "Run `cargo make commit` so CI/guardrails run first."
)
GIT_ADD_MESSAGE = (
    f"{GIT_POLICY_PREFIX} Direct `git add` is blocked.\n"
    "Run `cargo make add <files>` instead."
)
SHELL_COMMAND_FLAGS = {"-c", "-lc"}
KNOWN_SHELLS = {"bash", "sh", "zsh", "dash", "ksh"}


def _nested_shell_commands(command: str) -> list[str]:
    try:
        tokens = shlex.split(command, posix=True)
    except ValueError:
        return []

    nested: list[str] = []
    for index, token in enumerate(tokens[:-1]):
        if os.path.basename(token).lower() not in KNOWN_SHELLS:
            continue

        next_token = tokens[index + 1]
        if next_token in SHELL_COMMAND_FLAGS or (next_token.startswith("-") and "c" in next_token[1:]):
            nested.append(tokens[index + 2])

    return nested


def _git_subcommand(command: str) -> str | None:
    try:
        tokens = shlex.split(command, posix=True)
    except ValueError:
        return None

    if not tokens:
        return None

    index = 0
    while index < len(tokens) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=\S+", tokens[index]):
        index += 1

    if index < len(tokens) and tokens[index] == "env":
        index += 1
        while index < len(tokens) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=\S+", tokens[index]):
            index += 1

    if index >= len(tokens) or os.path.basename(tokens[index]).lower() != "git":
        return None

    index += 1
    while index < len(tokens):
        token = tokens[index]
        if token == "--":
            index += 1
            break
        if token == "-c":
            index += 2
            continue
        if token.startswith("-"):
            index += 1
            continue
        return token.lower()

    if index < len(tokens):
        return tokens[index].lower()
    return None


def check_command(command: str) -> tuple[bool, str]:
    if not command:
        return False, ""

    for nested_command in _nested_shell_commands(command):
        should_block, message = check_command(nested_command)
        if should_block:
            return True, message

    subcommand = _git_subcommand(command)

    if subcommand == "commit":
        return True, GIT_COMMIT_MESSAGE

    if subcommand == "add":
        return True, GIT_ADD_MESSAGE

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
