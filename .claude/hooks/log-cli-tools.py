#!/usr/bin/env python3
"""
Hook: Log Codex/Gemini CLI tool invocations to .claude/logs/cli-tools.jsonl.

Disabled by default. Enable only when `CLAUDE_LOG_CLI_TOOLS=1`.
When enabled, stores metadata only (no prompt/response content).
"""

import json
import os
import sys
from datetime import datetime

MAX_LOG_SIZE = 10 * 1024 * 1024  # 10MB


def is_enabled() -> bool:
    return os.environ.get("CLAUDE_LOG_CLI_TOOLS", "").strip() == "1"


def get_log_path() -> str:
    project_dir = os.environ.get("CLAUDE_PROJECT_DIR", os.getcwd())
    log_dir = os.path.join(project_dir, ".claude", "logs")
    os.makedirs(log_dir, exist_ok=True)
    return os.path.join(log_dir, "cli-tools.jsonl")


def is_cli_tool_command(command: str) -> bool:
    command_lower = command.lower()
    return "codex " in command_lower or "gemini " in command_lower


def truncate_if_large(text: str, max_len: int = 2000) -> str:
    if len(text) > max_len:
        return text[:max_len] + f"... [truncated {len(text) - max_len} chars]"
    return text


def main():
    try:
        if not is_enabled():
            sys.exit(0)

        data = json.load(sys.stdin)
        tool_name = data.get("tool_name", "")

        if tool_name != "Bash":
            sys.exit(0)

        tool_input = data.get("tool_input", {})
        command = tool_input.get("command", "")

        if not is_cli_tool_command(command):
            sys.exit(0)

        log_path = get_log_path()

        # Rotate log if too large
        if os.path.exists(log_path) and os.path.getsize(log_path) > MAX_LOG_SIZE:
            backup = log_path + ".bak"
            os.replace(log_path, backup)

        log_entry = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "tool": tool_name,
            "command": "[REDACTED]",
            "output_preview": "[REDACTED]",
        }

        with open(log_path, "a") as f:
            f.write(json.dumps(log_entry, ensure_ascii=False) + "\n")

        sys.exit(0)

    except Exception as e:
        print(f"Hook error: {e}", file=sys.stderr)
        sys.exit(0)


if __name__ == "__main__":
    main()
