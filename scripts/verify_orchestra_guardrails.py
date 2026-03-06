#!/usr/bin/env python3
"""
Verify Claude orchestra hooks, permissions, and agent definitions structurally.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


SETTINGS_PATH = Path(".claude/settings.json")
BLOCK_HOOK_PATH = Path(".claude/hooks/block-direct-git-ops.py")
AGENTS_DIR = Path(".claude/agents")

EXPECTED_HOOK_PATHS = {
    ".claude/hooks/agent-router.py": "agent-router hook",
    ".claude/hooks/check-codex-before-write.py": "codex-before-write hook",
    ".claude/hooks/suggest-gemini-research.py": "gemini-research hook",
    ".claude/hooks/block-direct-git-ops.py": "direct git ops block hook",
    ".claude/hooks/error-to-codex.py": "error-to-codex hook",
    ".claude/hooks/post-test-analysis.py": "post-test-analysis hook",
    ".claude/hooks/check-codex-after-plan.py": "codex-after-plan hook",
    ".claude/hooks/log-cli-tools.py": "log-cli-tools hook",
    ".claude/hooks/lint-on-save.py": "lint-on-save hook",
    ".claude/hooks/post-implementation-review.py": "post-implementation-review hook",
}

EXPECTED_ALLOW = {
    "Bash(codex:*)": "codex permission",
    "Bash(gemini:*)": "gemini permission",
    "Bash(cargo make architecture-rules-verify-sync)": "architecture rules wrapper permission",
    "Bash(cargo make conventions-add:*)": "convention docs wrapper permission",
    "Bash(cargo make guides-add:*)": "external guides wrapper permission",
    "Bash(cargo make takt-failure-report:*)": "takt failure report wrapper permission",
    "Bash(cargo make ci)": "cargo make ci permission",
    "Bash(cargo make build-tools)": "cargo make build-tools permission",
    "Bash(cargo make verify-arch-docs)": "cargo make verify-arch-docs permission",
    "Bash(cargo make guides-list)": "cargo make guides-list permission",
    "Bash(cargo make takt-run)": "cargo make takt-run permission",
    "Bash(cargo make takt-render-personas)": "cargo make takt-render-personas permission",
    "Bash(cargo make takt-full-cycle:*)": "cargo make takt-full-cycle permission",
    "Bash(cargo make note:*)": "cargo make note permission",
    "Bash(git status:*)": "git status permission",
    "Bash(git diff:*)": "git diff permission",
    "Bash(git log:*)": "git log permission",
    "Bash(git branch:*)": "git branch permission (create/rename)",
    "Bash(cargo make add:*)": "cargo make add permission",
    "Bash(cargo make commit:*)": "cargo make commit permission",
}

FORBIDDEN_ALLOW = {
    "Bash(git:*)",
    "Bash(git add:*)",
    "Bash(git commit:*)",
    "Bash(git remote:*)",
    "Bash(git tag:*)",
    "Bash(cat:*)",
    "Bash(ls:*)",
    "Bash(find:*)",
    "Bash(grep:*)",
    "Bash(head:*)",
    "Bash(tail:*)",
    "Bash(wc:*)",
    "Bash(sort:*)",
    "Bash(uniq:*)",
    "Bash(diff:*)",
    "Bash(echo:*)",
    "Bash(pwd:*)",
    "Bash(cd:*)",
    "Bash(mkdir:*)",
    "Bash(touch:*)",
    "Bash(cp:*)",
    "Bash(mv:*)",
    "Bash(chmod:*)",
    "Bash(cargo:*)",
    "Bash(takt:*)",
    "Bash(docker:*)",
    "Bash(docker-compose:*)",
    "Bash(rustup:*)",
    "Bash(rustfmt:*)",
    "Bash(jq:*)",
    "Bash(sed:*)",
    "Bash(awk:*)",
    "Bash(env:*)",
    "Bash(xargs:*)",
    "Bash(python3:*)",
    "Bash(pytest:*)",
    "Bash(python3 scripts/architecture_rules.py:*)",
    "Bash(python3 scripts/convention_docs.py:*)",
    "Bash(python3 scripts/external_guides.py:*)",
    "Bash(python3 scripts/takt_failure_report.py:*)",
    "Bash(cargo make architecture-rules-verify-sync:*)",
    "Bash(cargo make build-tools:*)",
    "Bash(cargo make ci:*)",
    "Bash(cargo make guides-list:*)",
    "Bash(cargo make takt-render-personas:*)",
    "Bash(cargo make takt-run:*)",
    "Bash(cargo make verify-arch-docs:*)",
}

EXPECTED_DENY = {
    "Bash(cargo make --allow-private:*)": "host allow-private deny rule",
}

BLOCK_HOOK_MARKERS = {
    "sys.exit(2)": "hard block via sys.exit(2) confirmed",
    "GIT_ADD_MESSAGE": "git add block confirmed",
    "GIT_COMMIT_MESSAGE": "git commit block confirmed",
    "GIT_BRANCH_DELETE_MESSAGE": "git branch delete block confirmed",
}


def load_settings(path: Path) -> dict[str, Any]:
    try:
        with path.open(encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError as err:
        raise ValueError(f"Missing settings file: {path}") from err
    except json.JSONDecodeError as err:
        raise ValueError(f"Invalid JSON in {path}: line {err.lineno}") from err
    if not isinstance(data, dict):
        raise ValueError(f"{path} must decode to a JSON object")
    return data


def hook_commands(settings: dict[str, Any]) -> list[str]:
    hooks = settings.get("hooks")
    if not isinstance(hooks, dict):
        raise ValueError(".claude/settings.json missing object field 'hooks'")

    commands: list[str] = []
    for event_bindings in hooks.values():
        if not isinstance(event_bindings, list):
            raise ValueError("Each hooks event binding list must be an array")
        for binding in event_bindings:
            if not isinstance(binding, dict):
                raise ValueError("Each hooks event binding must be an object")
            nested_hooks = binding.get("hooks", [])
            if not isinstance(nested_hooks, list):
                raise ValueError("Each hooks binding must contain a hooks array")
            for hook in nested_hooks:
                if not isinstance(hook, dict):
                    raise ValueError("Each hook entry must be an object")
                command = hook.get("command")
                if isinstance(command, str):
                    commands.append(command)
    return commands


def permission_set(settings: dict[str, Any], key: str) -> set[str]:
    permissions = settings.get("permissions")
    if not isinstance(permissions, dict):
        raise ValueError(".claude/settings.json missing object field 'permissions'")

    values = permissions.get(key)
    if not isinstance(values, list):
        raise ValueError(f".claude/settings.json permissions.{key} must be an array")
    if any(not isinstance(item, str) for item in values):
        raise ValueError(f".claude/settings.json permissions.{key} entries must be strings")
    return set(values)


def emit_ok(message: str) -> None:
    print(f"[OK] {message}")


def emit_error(message: str) -> None:
    print(f"[ERROR] {message}")


def verify_hook_paths(commands: list[str]) -> bool:
    failed = False
    for hook_path, label in EXPECTED_HOOK_PATHS.items():
        if any(hook_path in command for command in commands):
            emit_ok(f"{SETTINGS_PATH}: {label}")
        else:
            emit_error(f"Missing in {SETTINGS_PATH}: {label}")
            failed = True

        if Path(hook_path).is_file():
            emit_ok(f"{hook_path}: file exists")
        else:
            emit_error(f"Missing hook file: {hook_path}")
            failed = True
    return failed


def verify_allowlist(allow: set[str]) -> bool:
    failed = False
    for entry, label in EXPECTED_ALLOW.items():
        if entry in allow:
            emit_ok(f"{SETTINGS_PATH}: {label}")
        else:
            emit_error(f"Missing in {SETTINGS_PATH}: {label}")
            failed = True

    for entry in sorted(FORBIDDEN_ALLOW):
        if entry in allow:
            emit_error(f"{SETTINGS_PATH} contains {entry} - direct access would be silently allowed")
            failed = True
        else:
            emit_ok(f"{SETTINGS_PATH}: {entry} absent")

    for entry in sorted(allow):
        if entry in FORBIDDEN_ALLOW:
            continue
        if entry.startswith("Bash(") and "scripts/" in entry:
            emit_error(f"{SETTINGS_PATH} contains {entry} - direct repo scripts must be routed through cargo make wrappers")
            failed = True
    return failed


def verify_denylist(deny: set[str]) -> bool:
    failed = False
    for entry, label in EXPECTED_DENY.items():
        if entry in deny:
            emit_ok(f"{SETTINGS_PATH}: {label}")
        else:
            emit_error(f"Missing in {SETTINGS_PATH}: {label}")
            failed = True
    return failed


def verify_env(settings: dict[str, Any]) -> bool:
    env = settings.get("env")
    if not isinstance(env, dict):
        emit_error(f"{SETTINGS_PATH} is missing env configuration")
        return True

    if env.get("CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS") == "1":
        emit_ok(f"{SETTINGS_PATH}: agent teams enabled")
        return False

    emit_error(f"Missing in {SETTINGS_PATH}: agent teams enabled")
    return True


def verify_block_hook() -> bool:
    if not BLOCK_HOOK_PATH.is_file():
        emit_error(f"Missing hard-block hook: {BLOCK_HOOK_PATH}")
        return True

    content = BLOCK_HOOK_PATH.read_text(encoding="utf-8")
    failed = False
    for marker, label in BLOCK_HOOK_MARKERS.items():
        if marker in content:
            emit_ok(f"{BLOCK_HOOK_PATH}: {label}")
        else:
            emit_error(f"{BLOCK_HOOK_PATH} does not include marker: {marker}")
            failed = True
    return failed


def verify_agent_definitions() -> bool:
    agent_files = list(AGENTS_DIR.glob("*.md")) if AGENTS_DIR.exists() else []
    if len(agent_files) >= 2:
        emit_ok(f"{AGENTS_DIR} has {len(agent_files)} markdown definitions.")
        return False

    emit_error(f"Expected at least 2 agent definitions in {AGENTS_DIR}, found: {len(agent_files)}")
    return True


def main() -> int:
    print("--- Verify orchestra guardrails ---")
    try:
        settings = load_settings(SETTINGS_PATH)
        commands = hook_commands(settings)
        allow = permission_set(settings, "allow")
        deny = permission_set(settings, "deny")
    except ValueError as err:
        emit_error(str(err))
        print("--- verify_orchestra_guardrails FAILED ---")
        return 1

    failed = False
    failed = verify_hook_paths(commands) or failed
    failed = verify_allowlist(allow) or failed
    failed = verify_denylist(deny) or failed
    failed = verify_env(settings) or failed
    failed = verify_block_hook() or failed
    failed = verify_agent_definitions() or failed

    if failed:
        print("--- verify_orchestra_guardrails FAILED ---")
        return 1

    print("--- verify_orchestra_guardrails PASSED ---")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
