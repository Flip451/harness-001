#!/usr/bin/env python3
"""
PreToolUse hook: Block direct git add/commit and git branch delete commands.
"""

import json
import os
import re
import shlex
import sys

from _shared import load_stdin_json, print_hook_error, tool_input

GIT_POLICY_PREFIX = "[Git Policy]"
GIT_COMMIT_MESSAGE = (
    f"{GIT_POLICY_PREFIX} Direct `git commit` is blocked.\n"
    "Use `/track:commit`, or write the message to `tmp/track-commit/commit-message.txt` "
    "and run `cargo make track-commit-message`."
)
GIT_ADD_MESSAGE = (
    f"{GIT_POLICY_PREFIX} Direct `git add` is blocked.\n"
    "For selective staging, write repo-relative paths to `tmp/track-commit/add-paths.txt` "
    "and run `cargo make track-add-paths`. Use `cargo make add-all` only when staging the whole worktree is intended."
)
GIT_BRANCH_DELETE_MESSAGE = (
    f"{GIT_POLICY_PREFIX} Direct `git branch -d/-D/--delete` is blocked.\n"
    "Branch create/rename is allowed, but branch deletion must be done manually by the user."
)
SHELL_COMMAND_FLAGS = {"-c", "-lc"}
KNOWN_SHELLS = {"bash", "sh", "zsh", "dash", "ksh"}
KNOWN_PYTHONS = {"python", "python3"}
GIT_COMMAND_LAUNCHERS = {"-exec", "-execdir", "xargs"}
SHELL_CONTROL_OPERATORS = {"&&", "||", ";", "&", "|", "(", ")", "\n"}
PYTHON_GIT_COMMAND_PATTERNS = (
    re.compile(r"\bgit\s+(add|commit)\b", re.IGNORECASE),
    # Bare name: subprocess.run(["git", "commit", ...])
    re.compile(r"['\"]git['\"]\s*,\s*['\"](add|commit)['\"]", re.IGNORECASE),
    # Absolute/relative path: subprocess.run(["/usr/bin/git", "commit", ...])
    re.compile(r"['\"][^'\"]*[/\\]git['\"]\s*,\s*['\"](add|commit)['\"]", re.IGNORECASE),
)


def _tokenize(command: str) -> list[str]:
    try:
        return shlex.split(command, posix=True)
    except ValueError:
        return []


def _split_shell_control_segments(command: str) -> list[str]:
    segments: list[str] = []
    current: list[str] = []
    saw_control_operator = False
    quote_char = ""
    escape_next = False
    index = 0

    while index < len(command):
        char = command[index]

        if escape_next:
            current.append(char)
            escape_next = False
            index += 1
            continue

        if char == "\\" and quote_char != "'":
            current.append(char)
            escape_next = True
            index += 1
            continue

        if quote_char:
            current.append(char)
            if char == quote_char:
                quote_char = ""
            index += 1
            continue

        if char in {"'", '"'}:
            quote_char = char
            current.append(char)
            index += 1
            continue

        operator = ""
        if command.startswith("&&", index):
            operator = "&&"
        elif command.startswith("||", index):
            operator = "||"
        elif char in {";", "&", "|", "(", ")", "\n"}:
            operator = char

        if operator:
            saw_control_operator = True
            segment = "".join(current).strip()
            if segment:
                segments.append(segment)
            current = []
            index += len(operator)
            continue

        current.append(char)
        index += 1

    if current:
        segment = "".join(current).strip()
        if segment:
            segments.append(segment)

    if not saw_control_operator:
        return [command]

    return segments or ([command] if command.strip() else [])


def _extract_balanced_command_substitution(command: str, start: int) -> tuple[str | None, int]:
    if not command.startswith("$(", start) or command.startswith("$((", start):
        return None, start

    depth = 1
    index = start + 2
    current: list[str] = []
    quote_char = ""
    escape_next = False

    while index < len(command):
        char = command[index]

        if escape_next:
            current.append(char)
            escape_next = False
            index += 1
            continue

        if char == "\\" and quote_char != "'":
            current.append(char)
            escape_next = True
            index += 1
            continue

        if quote_char == "'":
            current.append(char)
            if char == "'":
                quote_char = ""
            index += 1
            continue

        if char == '"':
            current.append(char)
            quote_char = "" if quote_char == '"' else '"'
            index += 1
            continue

        if char == "'" and not quote_char:
            current.append(char)
            quote_char = "'"
            index += 1
            continue

        if char == "`":
            current.append(char)
            nested, next_index = _extract_backtick_command_substitution(command, index)
            if nested is not None:
                current.append(nested)
                current.append("`")
                index = next_index
                continue
            index += 1
            continue

        if command.startswith("$(", index) and not command.startswith("$((", index):
            nested, next_index = _extract_balanced_command_substitution(command, index)
            if nested is None:
                return None, start
            current.append("$(")
            current.append(nested)
            current.append(")")
            index = next_index
            continue

        if char == "(":
            depth += 1
            current.append(char)
            index += 1
            continue

        if char == ")":
            depth -= 1
            if depth == 0:
                return "".join(current), index + 1
            current.append(char)
            index += 1
            continue

        current.append(char)
        index += 1

    return None, start


def _extract_backtick_command_substitution(command: str, start: int) -> tuple[str | None, int]:
    if start >= len(command) or command[start] != "`":
        return None, start

    index = start + 1
    current: list[str] = []
    escape_next = False

    while index < len(command):
        char = command[index]

        if escape_next:
            current.append(char)
            escape_next = False
            index += 1
            continue

        if char == "\\":
            current.append(char)
            escape_next = True
            index += 1
            continue

        if char == "`":
            return "".join(current), index + 1

        current.append(char)
        index += 1

    return None, start


def _nested_command_substitutions(command: str) -> list[str]:
    nested: list[str] = []
    quote_char = ""
    escape_next = False
    index = 0

    while index < len(command):
        char = command[index]

        if escape_next:
            escape_next = False
            index += 1
            continue

        if char == "\\" and quote_char != "'":
            escape_next = True
            index += 1
            continue

        if quote_char == "'":
            if char == "'":
                quote_char = ""
            index += 1
            continue

        if char == "'" and not quote_char:
            quote_char = "'"
            index += 1
            continue

        if char == '"' and quote_char != "'":
            quote_char = "" if quote_char == '"' else '"'
            index += 1
            continue

        if char == "`":
            nested_command, next_index = _extract_backtick_command_substitution(command, index)
            if nested_command is not None:
                nested.append(nested_command)
                index = next_index
                continue

        if command.startswith("$(", index) and quote_char != "'" and not command.startswith("$((", index):
            nested_command, next_index = _extract_balanced_command_substitution(command, index)
            if nested_command is not None:
                nested.append(nested_command)
                index = next_index
                continue

        index += 1

    return nested


def _skip_env_prefix(tokens: list[str], start: int = 0) -> int:
    index = start
    while index < len(tokens) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=\S+", tokens[index]):
        index += 1

    if index < len(tokens) and tokens[index] == "env":
        index += 1
        while index < len(tokens) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=\S+", tokens[index]):
            index += 1

    return index


def _is_python_binary(token: str) -> bool:
    basename = os.path.basename(token).lower()
    return basename in KNOWN_PYTHONS or basename.startswith("python")


def _nested_shell_commands(command: str) -> list[str]:
    tokens = _tokenize(command)
    if not tokens:
        return []

    nested: list[str] = []
    for index, token in enumerate(tokens[:-1]):
        if os.path.basename(token).lower() not in KNOWN_SHELLS:
            continue

        next_token = tokens[index + 1]
        if next_token in SHELL_COMMAND_FLAGS or (next_token.startswith("-") and "c" in next_token[1:]):
            if index + 2 < len(tokens):
                nested.append(tokens[index + 2])

    return nested


def _nested_python_commands(command: str) -> list[str]:
    tokens = _tokenize(command)
    if not tokens:
        return []

    nested: list[str] = []
    for index, token in enumerate(tokens[:-1]):
        if not _is_python_binary(token):
            continue

        flag_index = index + 1
        while flag_index < len(tokens):
            flag = tokens[flag_index]
            if flag == "-c":
                if flag_index + 1 < len(tokens):
                    nested.extend(_python_git_commands(tokens[flag_index + 1]))
                break
            if flag == "--":
                break
            if flag == "-m":
                break
            if flag.startswith("-"):
                flag_index += 1
                continue
            break

    return nested


def _python_git_commands(code: str) -> list[str]:
    nested: list[str] = []
    for pattern in PYTHON_GIT_COMMAND_PATTERNS:
        for match in pattern.finditer(code):
            nested.append(f"git {match.group(1).lower()}")
    return nested


def _git_subcommand_from_tokens(tokens: list[str], start: int) -> str | None:
    index = start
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


def _git_subcommand(command: str) -> str | None:
    tokens = _tokenize(command)
    if not tokens:
        return None

    direct_index = _skip_env_prefix(tokens)
    if direct_index < len(tokens) and os.path.basename(tokens[direct_index]).lower() == "git":
        return _git_subcommand_from_tokens(tokens, direct_index)

    for index, token in enumerate(tokens):
        if os.path.basename(token).lower() != "git" or index == 0:
            continue
        if tokens[index - 1] not in GIT_COMMAND_LAUNCHERS:
            continue
        return _git_subcommand_from_tokens(tokens, index)

    return None


def _is_git_branch_delete(command: str) -> bool:
    tokens = _tokenize(command)
    if not tokens:
        return False

    direct_index = _skip_env_prefix(tokens)
    if direct_index >= len(tokens) or os.path.basename(tokens[direct_index]).lower() != "git":
        return False

    index = direct_index + 1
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
        break

    if index >= len(tokens) or tokens[index].lower() != "branch":
        return False

    index += 1
    while index < len(tokens):
        token = tokens[index]
        if token in {"-d", "-D", "--delete"}:
            return True
        index += 1
    return False


def check_command(command: str) -> tuple[bool, str]:
    if not command:
        return False, ""

    segments = _split_shell_control_segments(command)
    if len(segments) != 1 or (segments and segments[0] != command):
        for segment in segments:
            should_block, message = check_command(segment)
            if should_block:
                return True, message
        return False, ""

    for nested_command in _nested_command_substitutions(command):
        should_block, message = check_command(nested_command)
        if should_block:
            return True, message

    for nested_command in _nested_shell_commands(command):
        should_block, message = check_command(nested_command)
        if should_block:
            return True, message

    for nested_command in _nested_python_commands(command):
        should_block, message = check_command(nested_command)
        if should_block:
            return True, message

    subcommand = _git_subcommand(command)

    if subcommand == "commit":
        return True, GIT_COMMIT_MESSAGE

    if subcommand == "add":
        return True, GIT_ADD_MESSAGE

    if subcommand == "branch" and _is_git_branch_delete(command):
        return True, GIT_BRANCH_DELETE_MESSAGE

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
