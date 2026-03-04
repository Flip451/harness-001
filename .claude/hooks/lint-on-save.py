#!/usr/bin/env python3
"""
PostToolUse hook: Run rustfmt and clippy on Rust files after Edit/Write.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

from _shared import load_stdin_json, print_hook_error, project_dir, tool_input

MAX_PATH_LENGTH = 4096
TOOLS_DAEMON_SERVICE = "tools-daemon"
CONTAINER_WORKSPACE = "/workspace"
LINT_ON_SAVE_PREFIX = "[lint-on-save]"
LINT_ON_SAVE_SUFFIX = "Run `cargo make clippy` for full details."


def validate_path(file_path: str) -> bool:
    return bool(file_path) and len(file_path) <= MAX_PATH_LENGTH and ".." not in file_path


def get_file_path(data: dict) -> str | None:
    file_path = tool_input(data).get("file_path")
    return file_path if isinstance(file_path, str) else None


def resolve_project_path(file_path: str, current_project_dir: str) -> Path:
    path = Path(file_path)
    if not path.is_absolute():
        path = Path(current_project_dir) / path
    return path.resolve()


def is_path_in_project(file_path: str, current_project_dir: str) -> bool:
    try:
        resolve_project_path(file_path, current_project_dir).relative_to(Path(current_project_dir).resolve())
        return True
    except ValueError:
        return False


def is_rust_file(path: str) -> bool:
    return path.endswith(".rs")


def find_cargo_manifest(file_path: str) -> str | None:
    current = Path(file_path).parent
    for _ in range(10):
        candidate = current / "Cargo.toml"
        if candidate.exists():
            return str(current)
        parent = current.parent
        if parent == current:
            break
        current = parent
    return None


def host_to_container_path(host_path: str, project_dir: str) -> str:
    rel = os.path.relpath(host_path, project_dir)
    return f"{CONTAINER_WORKSPACE}/{rel}"


def is_daemon_running(project_dir: str) -> bool:
    try:
        result = subprocess.run(
            ["docker", "compose", "ps", "--status", "running", "-q", TOOLS_DAEMON_SERVICE],
            cwd=project_dir,
            capture_output=True,
            text=True,
            timeout=10,
        )
        return result.returncode == 0 and bool(result.stdout.strip())
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return False


def run_in_daemon(cmd: list[str], workdir: str, project_dir: str) -> tuple[int, str, str]:
    container_workdir = host_to_container_path(workdir, project_dir)
    full_cmd = [
        "docker", "compose", "exec", "-T",
        "--workdir", container_workdir,
        TOOLS_DAEMON_SERVICE,
        *cmd,
    ]
    try:
        result = subprocess.run(
            full_cmd,
            cwd=project_dir,
            capture_output=True,
            text=True,
            timeout=60,
        )
        return result.returncode, result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        return 1, "", "Command timed out"
    except (FileNotFoundError, OSError) as err:
        return 1, "", str(err)


def build_lint_message(rel_path: str, issues: list[str]) -> str:
    return f"{LINT_ON_SAVE_PREFIX} Issues in {rel_path}: " + " | ".join(issues[:2]) + f" {LINT_ON_SAVE_SUFFIX}"


def build_hook_output(message: str) -> str:
    return json.dumps(
        {
            "hookSpecificOutput": {
                "hookEventName": "PostToolUse",
                "additionalContext": message,
            }
        }
    )


def main() -> None:
    try:
        if os.environ.get("TAKT_SESSION"):
            sys.exit(0)

        data = load_stdin_json()
        if data.get("tool_name", "") not in ["Edit", "Write"]:
            sys.exit(0)

        file_path = get_file_path(data)
        if not file_path or not validate_path(file_path) or not is_rust_file(file_path):
            sys.exit(0)

        current_project_dir = project_dir()
        if not is_path_in_project(file_path, current_project_dir):
            sys.exit(0)
        if not is_daemon_running(current_project_dir):
            sys.exit(0)

        resolved_file_path = str(resolve_project_path(file_path, current_project_dir))
        crate_dir = find_cargo_manifest(resolved_file_path) or current_project_dir
        rel_path = os.path.relpath(resolved_file_path, current_project_dir)
        container_file_path = host_to_container_path(resolved_file_path, current_project_dir)
        issues: list[str] = []

        ret, stdout, stderr = run_in_daemon(
            ["rustfmt", "--edition", "2024", container_file_path],
            workdir=crate_dir,
            project_dir=current_project_dir,
        )
        if ret != 0:
            issues.append(f"rustfmt failed: {(stderr or stdout or 'unknown error')[:1500]}")

        ret, stdout, stderr = run_in_daemon(
            ["cargo", "clippy", "--", "-D", "warnings"],
            workdir=crate_dir,
            project_dir=current_project_dir,
        )
        if ret != 0:
            issues.append(f"clippy: {(stderr or stdout or 'unknown error')[:1500]}")

        if issues:
            print(build_hook_output(build_lint_message(rel_path, issues)))

        sys.exit(0)

    except Exception as err:
        print_hook_error(err)
        sys.exit(0)


if __name__ == "__main__":
    main()
