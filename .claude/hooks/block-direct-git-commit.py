#!/usr/bin/env python3
"""
PreToolUse hook: Block direct git commit commands.

Policy:
- Disallow direct `git commit` (including common variants/options).
- Require using `cargo make commit` instead.
"""

import json
import re
import sys


# Match direct git commit, including variants like:
# - git commit -m "..."
# - git -c user.name=... commit -m "..."
# - VAR=1 git commit ...
GIT_COMMIT_PATTERN = re.compile(
    r"(^|[;&|()]\s*)"
    r"(?:[A-Za-z_][A-Za-z0-9_]*=\S+\s+)*"
    r"git\b(?:\s+-[A-Za-z][^\s]*)*(?:\s+--[^\s]+(?:=\S+)?)*(?:\s+-c\s+\S+)*"
    r"\s+commit\b",
    re.IGNORECASE,
)


def should_block(command: str) -> bool:
    if not command:
        return False
    # Explicitly allow the policy-compliant wrapper path.
    if "cargo make commit" in command:
        return False
    return bool(GIT_COMMIT_PATTERN.search(command))


def main() -> None:
    try:
        data = json.load(sys.stdin)
        tool_name = data.get("tool_name", "")

        if tool_name != "Bash":
            sys.exit(0)

        tool_input = data.get("tool_input", {})
        command = tool_input.get("command", "")

        if not should_block(command):
            sys.exit(0)

        # Exit code 2 signals a hard block to Claude Code CLI.
        # Print a plain message so Claude Code displays the reason to the user.
        print(
            "[Commit Policy] Direct `git commit` is blocked.\n"
            "Run `cargo make commit` so CI/guardrails run first."
        )
        sys.exit(2)

    except Exception as e:
        # Fail-open to avoid breaking unrelated workflows due to hook bugs.
        print(f"Hook error: {e}", file=sys.stderr)
        sys.exit(0)


if __name__ == "__main__":
    main()
