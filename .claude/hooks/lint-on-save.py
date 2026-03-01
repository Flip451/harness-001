#!/usr/bin/env python3
"""
PostToolUse hook: Run rustfmt and clippy on Rust files after Edit/Write.

Triggered after Edit or Write tools modify .rs files.
Runs rustfmt (format) and clippy (lint) inside the tools-daemon Docker container.

If tools-daemon is not running (or Docker is unavailable for any reason),
the hook skips silently — CI still enforces lint quality.

Start the daemon with: cargo make tools-up
"""

import json
import os
import subprocess
import sys
from pathlib import Path

MAX_PATH_LENGTH = 4096

# Docker Compose service name for the resident lint container.
TOOLS_DAEMON_SERVICE = "tools-daemon"

# Container workspace root (matches compose.yml volume mount .:/workspace).
CONTAINER_WORKSPACE = "/workspace"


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


def host_to_container_path(host_path: str, project_dir: str) -> str:
    """Convert an absolute host path to the equivalent container path.

    The compose volume mounts project_dir to CONTAINER_WORKSPACE.
    Example: /home/user/proj/libs/domain -> /workspace/libs/domain
    """
    rel = os.path.relpath(host_path, project_dir)
    return f"{CONTAINER_WORKSPACE}/{rel}"


def is_daemon_running(project_dir: str) -> bool:
    """Return True only when tools-daemon is confirmed running.

    Uses `docker compose ps --status running -q` which outputs the container ID
    when running, or empty string otherwise.  Any failure (Docker not installed,
    socket permission denied, daemon not started, etc.) is treated as False so
    the hook always degrades gracefully to silent skip.
    """
    try:
        result = subprocess.run(
            [
                "docker", "compose", "ps",
                "--status", "running",
                "-q",
                TOOLS_DAEMON_SERVICE,
            ],
            cwd=project_dir,
            capture_output=True,
            text=True,
            timeout=10,
        )
        return result.returncode == 0 and bool(result.stdout.strip())
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return False


def run_in_daemon(
    cmd: list[str], workdir: str, project_dir: str
) -> tuple[int, str, str]:
    """Run a command inside tools-daemon via docker compose exec.

    Caller must ensure is_daemon_running() returned True before calling this.
    """
    container_workdir = host_to_container_path(workdir, project_dir)
    full_cmd = [
        "docker", "compose", "exec",
        "-T",
        "--workdir", container_workdir,
        TOOLS_DAEMON_SERVICE,
    ] + cmd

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
    except (FileNotFoundError, OSError) as e:
        return 1, "", str(e)


def main() -> None:
    # Skip inside takt sessions to prevent double Docker exec
    # (takt sets TAKT_SESSION=1 via Makefile env before spawning claude)
    if os.environ.get("TAKT_SESSION"):
        return

    file_path = get_file_path()
    if not file_path:
        return

    if not validate_path(file_path):
        return

    if not is_rust_file(file_path):
        return

    project_dir = os.environ.get("CLAUDE_PROJECT_DIR", os.getcwd())

    # Pre-check: silently skip if tools-daemon is unavailable for any reason.
    if not is_daemon_running(project_dir):
        return

    crate_dir = find_cargo_manifest(file_path) or project_dir

    rel_path = (
        os.path.relpath(file_path, project_dir)
        if file_path.startswith(project_dir)
        else file_path
    )

    container_file_path = host_to_container_path(file_path, project_dir)

    issues: list[str] = []

    # Run rustfmt on the specific file inside the daemon container.
    ret, stdout, stderr = run_in_daemon(
        ["rustfmt", "--edition", "2024", container_file_path],
        workdir=crate_dir,
        project_dir=project_dir,
    )
    if ret != 0:
        issues.append(f"rustfmt failed: {stderr or stdout}")

    # Run clippy on the crate inside the daemon container.
    ret, stdout, stderr = run_in_daemon(
        ["cargo", "clippy", "--", "-D", "warnings"],
        workdir=crate_dir,
        project_dir=project_dir,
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
        print(json.dumps(result))


if __name__ == "__main__":
    main()
