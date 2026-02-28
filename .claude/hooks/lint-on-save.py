#!/usr/bin/env python3
"""
PostToolUse hook: Run rustfmt and clippy on Rust files after Edit/Write.

Triggered after Edit or Write tools modify .rs files.
Runs rustfmt (format) and clippy (lint) on the modified file's crate.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

MAX_PATH_LENGTH = 4096


def validate_path(file_path: str) -> bool:
    if not file_path or len(file_path) > MAX_PATH_LENGTH:
        return False
    if ".." in file_path:
        return False
    return True


def get_file_path() -> str | None:
    try:
        data = json.load(sys.stdin)
        tool_input = data.get("tool_input", {})
        return tool_input.get("file_path")
    except (json.JSONDecodeError, Exception):
        return None


def is_rust_file(path: str) -> bool:
    return path.endswith(".rs")


def find_cargo_manifest(file_path: str) -> str | None:
    """Walk up directories to find the nearest Cargo.toml."""
    p = Path(file_path).parent
    for _ in range(10):
        candidate = p / "Cargo.toml"
        if candidate.exists():
            return str(p)
        parent = p.parent
        if parent == p:
            break
        p = parent
    return None


def run_command(cmd: list[str], cwd: str) -> tuple[int, str, str]:
    try:
        result = subprocess.run(
            cmd,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=60,
        )
        return result.returncode, result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        return 1, "", "Command timed out"
    except FileNotFoundError:
        return 1, "", f"Command not found: {cmd[0]}"


def main() -> None:
    file_path = get_file_path()
    if not file_path:
        return

    if not validate_path(file_path):
        return

    if not is_rust_file(file_path):
        return

    project_dir = os.environ.get("CLAUDE_PROJECT_DIR", os.getcwd())
    crate_dir = find_cargo_manifest(file_path) or project_dir

    rel_path = (
        os.path.relpath(file_path, project_dir)
        if file_path.startswith(project_dir)
        else file_path
    )

    issues: list[str] = []

    # Run rustfmt on the specific file
    ret, stdout, stderr = run_command(
        ["rustfmt", "--edition", "2024", file_path],
        cwd=crate_dir,
    )
    if ret != 0:
        issues.append(f"rustfmt failed: {stderr or stdout}")

    # Run clippy on the crate (needs crate context)
    ret, stdout, stderr = run_command(
        ["cargo", "clippy", "--", "-D", "warnings"],
        cwd=crate_dir,
    )
    if ret != 0:
        output = stderr or stdout
        if output.strip():
            issues.append(f"clippy: {output[:1500]}")

    if issues:
        result = {
            "hookSpecificOutput": {
                "additionalContext": (
                    f"[lint-on-save] Issues in {rel_path}: "
                    + " | ".join(issues[:2])
                    + " Run `cargo make clippy` for full details."
                )
            }
        }
        print(json.dumps(result), file=sys.stderr)
    else:
        print(f"[lint-on-save] OK: {rel_path} passed rustfmt + clippy")


if __name__ == "__main__":
    main()
