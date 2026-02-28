#!/usr/bin/env python3
"""
PostToolUse hook: Suggest Codex review after significant Rust implementations.

Tracks .rs file changes and suggests code review when substantial
Rust code has been written in the session.
"""

import json
import os
import sys

MAX_PATH_LENGTH = 4096
MAX_CONTENT_LENGTH = 1_000_000
MIN_FILES_FOR_REVIEW = 3
MIN_LINES_FOR_REVIEW = 80


def get_state_file() -> str:
    project_dir = os.environ.get("CLAUDE_PROJECT_DIR")
    if project_dir:
        logs_dir = os.path.join(project_dir, ".claude", "logs")
    else:
        logs_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs"
        )
    return os.path.join(logs_dir, "post-implementation-review-state.json")


def validate_input(file_path: str, content: str) -> bool:
    if not file_path or len(file_path) > MAX_PATH_LENGTH:
        return False
    if len(content) > MAX_CONTENT_LENGTH:
        return False
    if ".." in file_path:
        return False
    return True


def load_state() -> dict:
    try:
        state_file = get_state_file()
        if os.path.exists(state_file):
            with open(state_file) as f:
                import json as _json
                return _json.load(f)
    except Exception:
        pass
    return {"files_changed": [], "total_lines": 0, "review_suggested": False}


def save_state(state: dict):
    try:
        state_file = get_state_file()
        os.makedirs(os.path.dirname(state_file), exist_ok=True)
        with open(state_file, "w") as f:
            import json as _json
            _json.dump(state, f)
    except Exception:
        pass


def count_lines(content: str) -> int:
    lines = content.split("\n")
    meaningful = [
        line for line in lines
        if line.strip()
        and not line.strip().startswith("//")
        and not line.strip().startswith("/*")
        and not line.strip().startswith("*")
    ]
    return len(meaningful)


def should_suggest_review(state: dict) -> tuple[bool, str]:
    if state.get("review_suggested"):
        return False, ""
    files_count = len(state.get("files_changed", []))
    total_lines = state.get("total_lines", 0)
    if files_count >= MIN_FILES_FOR_REVIEW:
        return True, f"{files_count} Rust files modified"
    if total_lines >= MIN_LINES_FOR_REVIEW:
        return True, f"{total_lines}+ lines of Rust code written"
    return False, ""


def main():
    try:
        data = json.load(sys.stdin)
        tool_name = data.get("tool_name", "")

        if tool_name not in ["Write", "Edit"]:
            sys.exit(0)

        tool_input = data.get("tool_input", {})
        file_path = tool_input.get("file_path", "")
        content = tool_input.get("content", "") or tool_input.get("new_string", "")

        if not validate_input(file_path, content):
            sys.exit(0)

        # Rust source files and Cargo.toml only
        if not any(file_path.endswith(ext) for ext in [".rs", ".toml"]):
            sys.exit(0)

        state = load_state()
        if file_path not in state["files_changed"]:
            state["files_changed"].append(file_path)
        state["total_lines"] += count_lines(content)
        save_state(state)

        should_review, reason = should_suggest_review(state)

        if should_review:
            state["review_suggested"] = True
            save_state(state)

            output = {
                "hookSpecificOutput": {
                    "hookEventName": "PostToolUse",
                    "additionalContext": (
                        f"[Rust Code Review Suggestion] {reason} in this session. "
                        "Consider having Codex review the Rust implementation for: "
                        "ownership/lifetime correctness, idiomatic patterns, error handling, "
                        "and performance characteristics. "
                        "**Recommended**: `codex exec --model gpt-5.3-codex --sandbox read-only --full-auto "
                        "'Review this Rust implementation: $(git diff)' 2>/dev/null`"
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
