#!/usr/bin/env python3
"""
PreToolUse hook: Check if Codex consultation is recommended before Write/Edit.

Rust-specific: suggests Codex for trait definitions, async code,
ownership-heavy patterns, and new module creation.
"""

import json
import sys
from pathlib import Path

MAX_PATH_LENGTH = 4096
MAX_CONTENT_LENGTH = 1_000_000

DESIGN_INDICATORS_PATH = [
    "DESIGN.md", "ARCHITECTURE.md",
    "domain/", "/domain/",
    "port/", "/port/",
    "adapter/", "/adapter/",
    "usecase/", "/usecase/",
    "lib.rs",
    "mod.rs",
]

DESIGN_INDICATORS_CONTENT = [
    "pub trait ",
    "impl Trait",
    "async fn",
    "#[async_trait]",
    "Arc<dyn ",
    "Box<dyn ",
    "PhantomData",
    "unsafe ",
]

SIMPLE_EDIT_PATHS = [
    ".gitignore", "README.md", "CHANGELOG.md",
    "Cargo.toml", ".env.example",
    "conductor/product.md", "conductor/tracks.md",
]


def validate_input(file_path: str, content: str) -> bool:
    if not file_path or len(file_path) > MAX_PATH_LENGTH:
        return False
    if len(content) > MAX_CONTENT_LENGTH:
        return False
    if ".." in file_path:
        return False
    return True


def should_suggest_codex(file_path: str, content: str | None = None) -> tuple[bool, str]:
    filepath_lower = file_path.lower()

    for pattern in SIMPLE_EDIT_PATHS:
        if pattern.lower() in filepath_lower:
            return False, ""

    for indicator in DESIGN_INDICATORS_PATH:
        if indicator.lower() in filepath_lower:
            return True, f"File path contains '{indicator}' — likely a Rust design/domain file"

    if content:
        for indicator in DESIGN_INDICATORS_CONTENT:
            if indicator in content:
                return True, f"Content contains '{indicator}' — Rust ownership/trait/async design pattern"

        # New significant .rs files in src/
        if file_path.endswith(".rs") and ("/src/" in file_path or file_path.startswith("src/")):
            if len(content) > 200:
                return True, "New Rust source file — consider architecture review before writing"

    return False, ""


def main():
    try:
        data = json.load(sys.stdin)
        tool_input = data.get("tool_input", {})
        file_path = tool_input.get("file_path", "")
        content = tool_input.get("content", "") or tool_input.get("new_string", "")

        if not validate_input(file_path, content):
            sys.exit(0)

        should_suggest, reason = should_suggest_codex(file_path, content)

        if should_suggest:
            output = {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "additionalContext": (
                        f"[Codex Consultation Reminder] {reason}. "
                        "For Rust trait design, ownership patterns, and async architecture, "
                        "Codex provides high-quality recommendations. "
                        "**Recommended**: "
                        "`codex exec --model gpt-5.3-codex --sandbox read-only --full-auto "
                        "'Review this Rust design: {description}' 2>/dev/null`"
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
