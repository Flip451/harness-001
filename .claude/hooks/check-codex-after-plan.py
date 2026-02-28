#!/usr/bin/env python3
"""
PostToolUse hook: Suggest Codex design validation after Task tool (planning).

When a plan subagent completes, suggest Codex review of the plan
to catch design issues before implementation begins.
"""

import json
import sys


PLAN_KEYWORDS = [
    "plan", "design", "architecture", "spec", "implement",
    "startproject", "newtrack", "track",
    "計画", "設計", "仕様", "実装",
]


def looks_like_plan_task(tool_input: dict) -> bool:
    prompt = tool_input.get("prompt", "").lower()
    description = tool_input.get("description", "").lower()
    combined = prompt + " " + description
    return any(kw in combined for kw in PLAN_KEYWORDS)


def main():
    try:
        data = json.load(sys.stdin)
        tool_name = data.get("tool_name", "")

        if tool_name != "Task":
            sys.exit(0)

        tool_input = data.get("tool_input", {})
        if not looks_like_plan_task(tool_input):
            sys.exit(0)

        output = {
            "hookSpecificOutput": {
                "hookEventName": "PostToolUse",
                "additionalContext": (
                    "[Codex Design Review] A planning task just completed. "
                    "Before starting implementation, consider having Codex validate "
                    "the Rust design for: trait correctness, ownership model, "
                    "async compatibility (Send+Sync bounds), and error type hierarchy. "
                    "`codex exec --model gpt-5.3-codex --sandbox read-only --full-auto "
                    "'Review this Rust design plan: {plan summary}' 2>/dev/null`"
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
