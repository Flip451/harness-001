#!/usr/bin/env python3
"""
PostToolUse hook: Targeted detector for Rust test/build command failures.

Unlike error-to-codex.py (broad detector), this hook only activates for
test/build-like commands and applies stricter failure heuristics.
"""

import json
import re
import sys

TEST_BUILD_COMMANDS = [
    "cargo test",
    "cargo nextest",
    "cargo build",
    "cargo check",
    "cargo clippy",
    "cargo make test",
    "cargo make ci",
    "cargo make clippy",
    "cargo make fmt",
    "takt run",
]

FAILURE_PATTERNS = [
    r"error\[E\d{4}\]",
    r"^error:",
    r"FAILED",
    r"test .* FAILED",
    r"thread '.*' panicked",
    r"assertion `left == right` failed",
    r"aborting due to",
    r"Clippy.*error",
]

SIMPLE_ERRORS = [
    "command not found",
    "No such file or directory",
]


def is_test_or_build_command(command: str) -> bool:
    command_lower = command.lower()
    return any(cmd in command_lower for cmd in TEST_BUILD_COMMANDS)


def has_complex_failure(output: str) -> tuple[bool, str]:
    for simple in SIMPLE_ERRORS:
        if simple in output and output.count("\n") < 5:
            return False, ""

    failure_count = 0
    for pattern in FAILURE_PATTERNS:
        matches = re.findall(pattern, output, re.IGNORECASE | re.MULTILINE)
        if matches:
            failure_count += len(matches)

    if re.search(r"error\[E\d{4}\]", output):
        return True, "Rust compiler error (with error code)"

    if re.search(r"thread '.*' panicked", output):
        return True, "Test panic detected"

    if failure_count >= 2:
        return True, f"Multiple Rust failures detected ({failure_count} issues)"

    return False, ""


def main():
    try:
        data = json.load(sys.stdin)
        tool_name = data.get("tool_name", "")

        if tool_name != "Bash":
            sys.exit(0)

        tool_input = data.get("tool_input", {})
        tool_response = data.get("tool_response", {})
        command = tool_input.get("command", "")
        tool_output = (
            tool_response.get("stdout", "")
            or tool_response.get("content", "")
            or str(tool_response)
        )

        if not is_test_or_build_command(command):
            sys.exit(0)

        has_failure, reason = has_complex_failure(tool_output)

        if has_failure:
            output = {
                "hookSpecificOutput": {
                    "hookEventName": "PostToolUse",
                    "additionalContext": (
                        f"[Codex Debug Suggestion] {reason}. "
                        "For Rust errors, pass the full error including error codes (E0XXX), "
                        "file paths, and relevant code context to Codex. "
                        "`codex exec --model gpt-5.3-codex --sandbox read-only --full-auto "
                        "'Debug this Rust error: <full error>' 2>/dev/null`"
                    )
                }
            }
            print(json.dumps(output))

        sys.exit(0)

    except Exception as e:
        print(f"Hook error: {e}", file=sys.stderr)
        sys.exit(0)


if __name__ == "__main__":
    main()
