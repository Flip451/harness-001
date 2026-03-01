#!/usr/bin/env python3
"""
PostToolUse hook: Broad Bash error detector that suggests codex-debugger.
"""

import json
import re
import sys

from _shared import load_stdin_json, print_hook_error, tool_input

ERROR_PATTERNS = [
    r"error\[E\d{4}\]",
    r"^error: ",
    r"cannot borrow",
    r"does not live long enough",
    r"mismatched types",
    r"trait bound.*not satisfied",
    r"use of moved value",
    r"cannot move out of",
    r"test .* FAILED",
    r"thread '.*' panicked",
    r"assertion `left == right` failed",
    r"aborting due to",
    r"Traceback \(most recent call last\)",
    r"(?:Error|Exception):\s+\S",
    r"FAIL[ED:\s]",
    r"fatal:",
    r"segmentation fault",
]

IGNORE_COMMANDS = [
    "git status", "git log", "git diff", "git branch",
    "ls", "pwd", "cat", "head", "tail", "echo", "which", "tree",
]

SKIP_COMMANDS = ["codex ", "gemini "]
MIN_OUTPUT_LENGTH = 20


def should_ignore_command(command: str) -> bool:
    stripped = command.strip()
    if any(stripped.startswith(ignore) for ignore in IGNORE_COMMANDS):
        return True
    return any(skip in stripped for skip in SKIP_COMMANDS)


def detect_errors(output: str) -> list[str]:
    return [
        pattern
        for pattern in ERROR_PATTERNS
        if re.search(pattern, output, re.IGNORECASE | re.MULTILINE)
    ]


def is_rust_error(output: str) -> bool:
    rust_patterns = [r"error\[E\d{4}\]", r"cannot borrow", r"thread '.*' panicked"]
    return any(re.search(pattern, output) for pattern in rust_patterns)


def main() -> None:
    try:
        data = load_stdin_json()
        if data.get("tool_name", "") != "Bash":
            sys.exit(0)

        tool_input_data = tool_input(data)
        tool_response = data.get("tool_response", {})
        command = tool_input_data.get("command", "")
        tool_output = tool_response.get("stdout", "") or tool_response.get("content", "") or str(tool_response)

        if not command or not tool_output or len(tool_output) < MIN_OUTPUT_LENGTH or should_ignore_command(command):
            sys.exit(0)

        errors = detect_errors(tool_output)
        if errors:
            rust_context = (
                " This is a Rust compile/borrow error -- pass the FULL error output "
                "including the error code (e.g., E0382) to Codex for accurate diagnosis."
                if is_rust_error(tool_output)
                else ""
            )
            output = {
                "hookSpecificOutput": {
                    "hookEventName": "PostToolUse",
                    "additionalContext": (
                        f"[Error Detected] {len(errors)} error pattern(s) found in command output.{rust_context} "
                        "**Action**: Use Codex to analyze this error. "
                        "`codex exec --model gpt-5.3-codex --sandbox read-only --full-auto "
                        "'Analyze this Rust error: <full error output>' 2>/dev/null`"
                    ),
                }
            }
            print(json.dumps(output))

        sys.exit(0)

    except Exception as err:
        print_hook_error(err)
        sys.exit(0)


if __name__ == "__main__":
    main()
