#!/usr/bin/env python3
"""
PostToolUse hook: Suggest Codex design validation after Task tool (planning).

When a plan subagent completes, suggest Codex review of the plan
to catch design issues before implementation begins.
"""

import json
import sys


PLAN_INPUT_KEYWORDS = [
    "plan", "design", "architecture", "spec",
    "startproject", "newtrack", "track",
    "計画", "設計", "仕様",
]

PLAN_OUTPUT_KEYWORDS = [
    "plan.md", "spec.md", "design",
    "architecture", "implementation plan",
    "計画", "設計", "仕様",
]


def looks_like_plan_task(tool_input: dict, tool_response: dict) -> bool:
    prompt = tool_input.get("prompt", "").lower()
    description = tool_input.get("description", "").lower()
    combined_input = prompt + " " + description

    response_text = " ".join([
        str(tool_response.get("stdout", "")),
        str(tool_response.get("content", "")),
        str(tool_response.get("result", "")),
    ]).lower()

    input_match = any(kw in combined_input for kw in PLAN_INPUT_KEYWORDS)
    output_match = any(kw in response_text for kw in PLAN_OUTPUT_KEYWORDS)
    return input_match or output_match


def main():
    try:
        data = json.load(sys.stdin)
        tool_name = data.get("tool_name", "")

        if tool_name != "Task":
            sys.exit(0)

        tool_input = data.get("tool_input", {})
        tool_response = data.get("tool_response", {})
        if not looks_like_plan_task(tool_input, tool_response):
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
