#!/usr/bin/env python3
"""
PostToolUse hook: Suggest Codex design validation after Task tool (planning).

When a planning subagent completes, suggest Codex review of the plan
to catch design issues before implementation begins.

Filtering strategy (reduces false positives from research/explore agents):
- Exclude Explore subagents entirely (they research, not plan).
- Require BOTH input keywords AND output keywords to match (AND logic).
  Using OR caused spurious triggers on Explore/research task completions.
"""

import json
import sys


# These keywords in the Task prompt/description indicate a planning intent.
PLAN_INPUT_KEYWORDS = [
    "plan", "architecture", "spec",
    "startproject", "newtrack", "track",
    "計画", "設計", "仕様",
]

# These keywords in the Task response indicate a plan artifact was produced.
# Kept deliberately specific (file names > generic words) to avoid broad matches.
PLAN_OUTPUT_KEYWORDS = [
    "plan.md", "spec.md",
    "implementation plan",
    "計画", "仕様",
]

# Subagent types that should never trigger this hook.
EXCLUDED_SUBAGENT_TYPES = {"explore"}


def looks_like_plan_task(tool_input: dict, tool_response: dict) -> bool:
    # Explore agents are for research/exploration, not planning.
    subagent_type = (tool_input.get("subagent_type") or "").lower()
    if subagent_type in EXCLUDED_SUBAGENT_TYPES:
        return False

    prompt = (tool_input.get("prompt") or "").lower()
    description = (tool_input.get("description") or "").lower()
    combined_input = prompt + " " + description

    response_text = " ".join([
        tool_response.get("stdout") or "",
        tool_response.get("content") or "",
        tool_response.get("result") or "",
    ]).lower()

    input_match = any(kw in combined_input for kw in PLAN_INPUT_KEYWORDS)
    output_match = any(kw in response_text for kw in PLAN_OUTPUT_KEYWORDS)

    # Require BOTH signals: a planning-intent prompt AND a plan artifact in output.
    # Using OR would trigger on any Explore/research task that happens to mention
    # words like "design" or "architecture" in its output.
    return input_match and output_match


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
