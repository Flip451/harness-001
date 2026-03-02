#!/usr/bin/env python3
"""
PostToolUse hook: Suggest Codex design validation after Task tool (planning).
"""

import json
import sys

from _shared import load_stdin_json, print_hook_error, tool_input, tool_response_text

PLAN_INPUT_KEYWORDS = [
    "plan", "architecture", "spec",
    "track:plan", "track:new", "track",
    "計画", "設計", "仕様",
]

PLAN_OUTPUT_KEYWORDS = [
    "plan.md", "spec.md",
    "implementation plan",
    "計画", "仕様",
]

EXCLUDED_SUBAGENT_TYPES = {"explore"}
DESIGN_REVIEW_PREFIX = "[Codex Design Review]"
DESIGN_REVIEW_MESSAGE = (
    f"{DESIGN_REVIEW_PREFIX} A planning task just completed. "
    "Before starting implementation, consider having Codex validate "
    "the Rust design for: trait correctness, ownership model, "
    "async compatibility (Send+Sync bounds), and error type hierarchy. "
    "`codex exec --model gpt-5.3-codex --sandbox read-only --full-auto "
    "'Review this Rust design plan: {plan summary}' 2>/dev/null`"
)


def looks_like_plan_task(task_input: dict, tool_response: dict) -> bool:
    subagent_type = (task_input.get("subagent_type") or "").lower()
    if subagent_type in EXCLUDED_SUBAGENT_TYPES:
        return False

    combined_input = ((task_input.get("prompt") or "") + " " + (task_input.get("description") or "")).lower()
    response_text = tool_response_text(tool_response).lower()

    input_match = any(keyword in combined_input for keyword in PLAN_INPUT_KEYWORDS)
    output_match = any(keyword in response_text for keyword in PLAN_OUTPUT_KEYWORDS)
    # Require both signals to avoid false positives from research/explore tasks.
    return input_match and output_match


def main() -> None:
    try:
        data = load_stdin_json()
        if data.get("tool_name", "") != "Task":
            sys.exit(0)

        tool_input_data = tool_input(data)
        tool_response = data.get("tool_response", {})
        if not looks_like_plan_task(tool_input_data, tool_response):
            sys.exit(0)

        output = {
            "hookSpecificOutput": {
                "hookEventName": "PostToolUse",
                "additionalContext": DESIGN_REVIEW_MESSAGE,
            }
        }
        print(json.dumps(output))
        sys.exit(0)

    except Exception as err:
        print_hook_error(err)
        sys.exit(0)


if __name__ == "__main__":
    main()
