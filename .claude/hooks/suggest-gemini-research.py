#!/usr/bin/env python3
"""
PreToolUse hook: Suggest using Gemini CLI before WebSearch/WebFetch.
"""

import json
import sys


def main() -> None:
    try:
        data = json.load(sys.stdin)
        tool_name = data.get("tool_name", "")
        if tool_name not in ["WebSearch", "WebFetch"]:
            sys.exit(0)

        tool_input = data.get("tool_input", {})
        query = tool_input.get("query", "") or tool_input.get("url", "")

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
        print(f"Hook error: {err}", file=sys.stderr)
        sys.exit(0)


if __name__ == "__main__":
    main()
