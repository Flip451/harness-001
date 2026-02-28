#!/usr/bin/env python3
"""
PreToolUse hook: Suggest using Gemini CLI before WebSearch/WebFetch.

Gemini CLI has Google Search grounding and 1M context,
making it more effective than WebSearch/WebFetch for research tasks.
"""

import json
import sys


def main():
    try:
        data = json.load(sys.stdin)
        tool_name = data.get("tool_name", "")

        if tool_name not in ["WebSearch", "WebFetch"]:
            sys.exit(0)

        tool_input = data.get("tool_input", {})
        query = tool_input.get("query", "") or tool_input.get("url", "")

        output = {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "additionalContext": (
                    f"[Gemini Research Suggestion] For '{query}', "
                    "consider using Gemini CLI instead of WebSearch/WebFetch. "
                    "Gemini CLI has Google Search grounding and 1M context for better research results. "
                    "Example: `gemini -p \"Research: {query}\" 2>/dev/null` "
                    "Save research results to .claude/docs/research/."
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
