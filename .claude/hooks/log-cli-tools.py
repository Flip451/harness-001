#!/usr/bin/env python3
"""
Hook: Log Codex/Gemini CLI tool invocations to .claude/logs/cli-tools.jsonl.

Disabled by default. Enable only when `CLAUDE_LOG_CLI_TOOLS=1`.
"""

import json
import os
import sys
from datetime import datetime, timezone

MAX_LOG_SIZE = 10 * 1024 * 1024


def is_enabled() -> bool:
    return os.environ.get("CLAUDE_LOG_CLI_TOOLS", "").strip() == "1"


def get_log_path() -> str:
    project_dir = os.environ.get("CLAUDE_PROJECT_DIR", os.getcwd())
    log_dir = os.path.join(project_dir, ".claude", "logs")
    os.makedirs(log_dir, exist_ok=True)
    return os.path.join(log_dir, "cli-tools.jsonl")


def is_cli_tool_command(command: str) -> bool:
    lowered = command.lower()
    return "codex " in lowered or "gemini " in lowered


def main() -> None:
    try:
        if not is_enabled():
            sys.exit(0)

        data = json.load(sys.stdin)
        if data.get("tool_name", "") != "Bash":
            sys.exit(0)

        command = data.get("tool_input", {}).get("command", "")
        if not is_cli_tool_command(command):
            sys.exit(0)

        log_path = get_log_path()
        if os.path.exists(log_path) and os.path.getsize(log_path) > MAX_LOG_SIZE:
            os.replace(log_path, log_path + ".bak")

        with open(log_path, "a", encoding="utf-8") as handle:
            handle.write(
                json.dumps(
                    {
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "tool": "Bash",
                        "command": "[REDACTED]",
                        "output_preview": "[REDACTED]",
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
        sys.exit(0)

    except Exception as err:
        print(f"Hook error: {err}", file=sys.stderr)
        sys.exit(0)


if __name__ == "__main__":
    main()
