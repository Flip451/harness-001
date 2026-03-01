#!/usr/bin/env python3
"""
Shared helpers for local Claude Python hooks.
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any


def load_stdin_json() -> dict[str, Any]:
    return json.load(sys.stdin)


def tool_input(data: dict[str, Any]) -> dict[str, Any]:
    value = data.get("tool_input", {})
    return value if isinstance(value, dict) else {}


def project_dir() -> str:
    return os.environ.get("CLAUDE_PROJECT_DIR", os.getcwd())


def print_hook_error(err: Exception) -> None:
    print(f"Hook error: {err}", file=sys.stderr)
