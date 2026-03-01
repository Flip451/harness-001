#!/usr/bin/env python3
"""
PreToolUse hook: Suggest using Gemini CLI before WebSearch/WebFetch.
"""

import json
import sys

from _shared import load_stdin_json, print_hook_error, tool_input


def main() -> None:
    try:
        data = load_stdin_json()
        tool_name = data.get("tool_name", "")
        if tool_name not in ["WebSearch", "WebFetch"]:
            sys.exit(0)

        tool_input_data = tool_input(data)
        query = tool_input_data.get("query", "") or tool_input_data.get("url", "")

        print(
            json.dumps(
                {
                    "hookSpecificOutput": {
                        "hookEventName": "PreToolUse",
                        "additionalContext": (
                            f"[Gemini Research Suggestion] For '{query}', "
                            "consider using Gemini CLI instead of WebSearch/WebFetch. "
                            "Gemini CLI has Google Search grounding and 1M context for better research results. "
                            'Example: `gemini -p "Research: {query}" 2>/dev/null` '
                            "Save research results to .claude/docs/research/."
                        ),
                    }
                }
            )
        )
        sys.exit(0)

    except Exception as err:
        print_hook_error(err)
        sys.exit(0)


if __name__ == "__main__":
    main()
