#!/usr/bin/env python3
"""
Render takt personas from the active agent profile and run takt with host overrides.
"""

from __future__ import annotations

import argparse
from copy import deepcopy
import importlib.util
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

PLACEHOLDER_PATTERN = re.compile(r"{{([A-Z0-9_]+)}}")
TASK_ITEM_PREFIX = "  - "
TASK_FIELD_PREFIX = "    "
QUEUE_SNAPSHOT_PROFILE_NAME = "__takt_queue_snapshot__"
ROLE_NAMES = {
    "planner": "planning",
    "implementer": "implementation",
    "reviewer": "review",
}
ROLE_SECOND_OPINION_TASKS = {
    "planner": "Review this Rust design and tighten the implementation plan.",
    "implementer": "Suggest a minimal Rust implementation fix for this blocker.",
    "reviewer": "Review this Rust implementation for correctness and risks.",
    "debugger": "Debug this Rust issue: <full error>",
    "researcher": "Rust pattern / crate issue: <topic>",
}


def project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def profiles_path(root: Path | None = None) -> Path:
    resolved_root = root or project_root()
    return resolved_root / ".claude" / "agent-profiles.json"


def tasks_path(root: Path | None = None) -> Path:
    resolved_root = root or project_root()
    return resolved_root / ".takt" / "tasks.yaml"


def load_agent_profiles_module(root: Path | None = None):
    resolved_root = root or project_root()
    hooks_dir = resolved_root / ".claude" / "hooks"
    module_path = hooks_dir / "_agent_profiles.py"
    if str(hooks_dir) not in sys.path:
        sys.path.insert(0, str(hooks_dir))
    spec = importlib.util.spec_from_file_location("takt_agent_profiles", module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load agent profile helper: {module_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_profiles(root: Path | None = None) -> dict[str, Any]:
    resolved_root = root or project_root()
    module = load_agent_profiles_module(resolved_root)
    return module.load_profiles(path=profiles_path(resolved_root))


def host_provider(root: Path | None = None, profiles: dict[str, Any] | None = None) -> str:
    resolved_root = root or project_root()
    module = load_agent_profiles_module(resolved_root)
    resolved_profiles = profiles if profiles is not None else load_profiles(resolved_root)
    return module.takt_host_provider(profiles=resolved_profiles)


def host_model(root: Path | None = None, profiles: dict[str, Any] | None = None) -> str:
    resolved_root = root or project_root()
    module = load_agent_profiles_module(resolved_root)
    resolved_profiles = profiles if profiles is not None else load_profiles(resolved_root)
    return module.takt_host_model(profiles=resolved_profiles)


def host_label(root: Path | None = None, profiles: dict[str, Any] | None = None) -> str:
    resolved_root = root or project_root()
    module = load_agent_profiles_module(resolved_root)
    resolved_profiles = profiles if profiles is not None else load_profiles(resolved_root)
    return module.takt_host_label(profiles=resolved_profiles)


def renderable_persona_files(root: Path | None = None) -> list[Path]:
    resolved_root = root or project_root()
    return sorted((resolved_root / ".takt" / "personas").glob("*.md"))


def runtime_personas_dir(root: Path | None = None) -> Path:
    resolved_root = root or project_root()
    return resolved_root / ".takt" / "runtime" / "personas"


def snapshot_key_for_capability(capability: str) -> str:
    return f"agent_{capability}"


def task_snapshot_keys(root: Path | None = None) -> tuple[str, ...]:
    resolved_root = root or project_root()
    module = load_agent_profiles_module(resolved_root)
    capability_keys = tuple(snapshot_key_for_capability(capability) for capability in module.REQUIRED_CAPABILITIES)
    return (
        "agent_profile_name",
        "agent_profile_version",
        *capability_keys,
        f"agent_{module.TAKT_HOST_PROVIDER_KEY}",
        f"agent_{module.TAKT_HOST_MODEL_KEY}",
    )


def _looks_like_shell_command(text: str) -> bool:
    stripped = text.strip()
    if not stripped:
        return False
    if stripped.startswith("/") or stripped.lower().startswith("continue "):
        return False
    return True


def _format_inline_example(text: str) -> str:
    stripped = text.strip()
    if _looks_like_shell_command(stripped):
        return f"`{stripped}`"
    return stripped


def _rendered_role_example(
    capability: str, profiles: dict[str, Any], root: Path | None = None
) -> str | None:
    resolved_root = root or project_root()
    module = load_agent_profiles_module(resolved_root)
    example = module.render_provider_example(
        capability,
        task=ROLE_SECOND_OPINION_TASKS[capability],
        profiles=profiles,
    )
    if not _looks_like_shell_command(example):
        return None
    return example


def build_role_profile_note(
    capability: str, profiles: dict[str, Any], root: Path | None = None
) -> str:
    resolved_root = root or project_root()
    module = load_agent_profiles_module(resolved_root)
    host = host_label(resolved_root, profiles)
    model = host_model(resolved_root, profiles)
    specialist = module.provider_label(capability, profiles=profiles)
    role_name = ROLE_NAMES[capability]
    if specialist == host:
        return (
            f"This takt run is hosted by {host} (model: `{model}`). "
            f"The active profile routes {role_name} work to the host provider, so continue in "
            "this movement unless the workflow explicitly sends work back for replanning or fixes."
        )

    note = (
        f"This takt run is hosted by {host} (model: `{model}`). "
        f"The active profile uses {specialist} as the {role_name} specialist for second-opinion "
        "work outside this run."
    )
    example = _rendered_role_example(capability, profiles, resolved_root)
    if example is not None:
        note += f" Example handoff: `{example}`."
    return note


def build_debugger_profile_note(profiles: dict[str, Any], root: Path | None = None) -> str:
    resolved_root = root or project_root()
    module = load_agent_profiles_module(resolved_root)
    host = host_label(resolved_root, profiles)
    model = host_model(resolved_root, profiles)
    debugger = module.provider_label("debugger", profiles=profiles)
    researcher = module.provider_label("researcher", profiles=profiles)
    return (
        f"This takt run is hosted by {host} (model: `{model}`). "
        f"The active profile routes debugger work to {debugger} and external research to "
        f"{researcher}."
    )


def build_support_note(
    capability: str, purpose: str, profiles: dict[str, Any], root: Path | None = None
) -> str:
    resolved_root = root or project_root()
    module = load_agent_profiles_module(resolved_root)
    label = module.provider_label(capability, profiles=profiles)
    example = module.render_provider_example(
        capability,
        task=ROLE_SECOND_OPINION_TASKS[capability],
        profiles=profiles,
    )
    return f"- {label} for {purpose}: {_format_inline_example(example)}"


def build_template_context(
    profiles: dict[str, Any], root: Path | None = None
) -> dict[str, str]:
    resolved_root = root or project_root()
    module = load_agent_profiles_module(resolved_root)
    return {
        "PLANNER_PROFILE_NOTE": build_role_profile_note("planner", profiles, resolved_root),
        "IMPLEMENTER_PROFILE_NOTE": build_role_profile_note("implementer", profiles, resolved_root),
        "REVIEWER_PROFILE_NOTE": build_role_profile_note("reviewer", profiles, resolved_root),
        "DEBUGGER_PROFILE_NOTE": build_debugger_profile_note(profiles, resolved_root),
        "DEBUGGER_PROVIDER_LABEL": module.provider_label("debugger", profiles=profiles),
        "RESEARCHER_PROVIDER_LABEL": module.provider_label("researcher", profiles=profiles),
        "DEBUGGER_SUPPORT_NOTE": build_support_note(
            "debugger",
            "ownership, trait design, and compiler diagnostics",
            profiles,
            resolved_root,
        ),
        "RESEARCH_SUPPORT_NOTE": build_support_note(
            "researcher",
            "crate research, pattern research, or external references",
            profiles,
            resolved_root,
        ),
    }


def render_template(template_text: str, context: dict[str, str]) -> str:
    def replace(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in context:
            raise ValueError(f"Unknown template placeholder: {key}")
        return context[key]

    rendered = PLACEHOLDER_PATTERN.sub(replace, template_text)
    unreplaced = PLACEHOLDER_PATTERN.findall(rendered)
    if unreplaced:
        missing = ", ".join(sorted(set(unreplaced)))
        raise ValueError(f"Unreplaced template placeholders remain: {missing}")
    return rendered


def render_personas(
    root: Path | None = None, profiles: dict[str, Any] | None = None
) -> list[Path]:
    resolved_root = root or project_root()
    resolved_profiles = profiles if profiles is not None else load_profiles(resolved_root)
    context = build_template_context(resolved_profiles, resolved_root)
    destination_dir = runtime_personas_dir(resolved_root)
    destination_dir.mkdir(parents=True, exist_ok=True)

    written: list[Path] = []
    for template_path in renderable_persona_files(resolved_root):
        rendered = render_template(template_path.read_text(encoding="utf-8"), context)
        destination_path = destination_dir / template_path.name
        destination_path.write_text(rendered, encoding="utf-8")
        written.append(destination_path)
    return written


def encode_task_scalar(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def parse_task_scalar(value: str) -> Any:
    stripped = value.strip()
    if stripped == "true":
        return True
    if stripped == "false":
        return False
    if stripped == "null":
        return None
    if len(stripped) >= 2 and stripped[0] == stripped[-1] and stripped[0] in {"'", '"'}:
        return stripped[1:-1]
    return stripped


def parse_tasks_file(root: Path | None = None) -> list[dict[str, Any]]:
    task_file = tasks_path(root)
    if not task_file.exists():
        return []

    tasks: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    for raw_line in task_file.read_text(encoding="utf-8").splitlines():
        if raw_line == "tasks:" or not raw_line.strip():
            continue
        if raw_line.startswith(TASK_ITEM_PREFIX):
            if current is not None:
                tasks.append(current)
            current = {}
            content = raw_line[len(TASK_ITEM_PREFIX):]
        elif raw_line.startswith(TASK_FIELD_PREFIX):
            if current is None:
                raise ValueError(f"Task field without task item in {task_file}")
            content = raw_line[len(TASK_FIELD_PREFIX):]
        else:
            raise ValueError(f"Unsupported tasks.yaml line: {raw_line}")

        if ":" not in content:
            raise ValueError(f"Unsupported task entry in {task_file}: {raw_line}")
        key, value = content.split(":", 1)
        current[key.strip()] = parse_task_scalar(value)

    if current is not None:
        tasks.append(current)
    return tasks


def active_profile_snapshot(
    root: Path | None = None, profiles: dict[str, Any] | None = None
) -> dict[str, str]:
    resolved_root = root or project_root()
    module = load_agent_profiles_module(resolved_root)
    resolved_profiles = profiles if profiles is not None else load_profiles(resolved_root)
    profile_name = module.active_profile_name(resolved_profiles)
    active_mapping = module.active_profile(resolved_profiles)
    snapshot: dict[str, str] = {
        "agent_profile_name": profile_name,
        "agent_profile_version": str(module.PROFILE_VERSION),
    }
    for capability in module.REQUIRED_CAPABILITIES:
        snapshot[snapshot_key_for_capability(capability)] = active_mapping[capability]
    snapshot[f"agent_{module.TAKT_HOST_PROVIDER_KEY}"] = module.takt_host_provider(
        profiles=resolved_profiles
    )
    snapshot[f"agent_{module.TAKT_HOST_MODEL_KEY}"] = module.takt_host_model(
        profiles=resolved_profiles
    )
    return snapshot


def append_snapshot_to_last_task(
    snapshot: dict[str, str], root: Path | None = None
) -> None:
    task_file = tasks_path(root)
    lines = task_file.read_text(encoding="utf-8").splitlines(keepends=True)
    last_item_index = max((idx for idx, line in enumerate(lines) if line.startswith(TASK_ITEM_PREFIX)), default=-1)
    if last_item_index == -1:
        raise ValueError(f"No task item found in {task_file}")

    insertion_index = len(lines)
    while insertion_index > last_item_index + 1 and lines[insertion_index - 1].startswith(TASK_FIELD_PREFIX + "agent_"):
        insertion_index -= 1

    snapshot_lines = [
        f"{TASK_FIELD_PREFIX}{key}: {encode_task_scalar(value)}\n"
        for key, value in snapshot.items()
    ]
    updated_lines = lines[:insertion_index] + snapshot_lines + lines[insertion_index:]
    task_file.write_text("".join(updated_lines), encoding="utf-8")


def task_display_name(task: dict[str, Any]) -> str:
    for key in ("name", "slug", "summary"):
        value = task.get(key)
        if isinstance(value, str) and value:
            return value
    return "<unknown-task>"


def task_snapshot(task: dict[str, Any], root: Path | None = None) -> dict[str, str] | None:
    snapshot_keys = task_snapshot_keys(root)
    present_keys = [key for key in snapshot_keys if key in task]
    if not present_keys:
        return None

    missing = [key for key in snapshot_keys if key not in task]
    if missing:
        missing_list = ", ".join(missing)
        raise ValueError(
            f"Task '{task_display_name(task)}' has an incomplete agent profile snapshot: "
            f"{missing_list}"
        )

    snapshot: dict[str, str] = {}
    for key in snapshot_keys:
        value = task.get(key)
        if value is None:
            raise ValueError(
                f"Task '{task_display_name(task)}' has null agent snapshot field '{key}'"
            )
        snapshot[key] = str(value)
    return snapshot


def profiles_from_snapshot(
    snapshot: dict[str, str], root: Path | None = None
) -> dict[str, Any]:
    resolved_root = root or project_root()
    module = load_agent_profiles_module(resolved_root)
    current_profiles = load_profiles(resolved_root)
    snapshot_profiles = deepcopy(current_profiles)

    snapshot_mapping: dict[str, str] = {}
    for capability in module.REQUIRED_CAPABILITIES:
        snapshot_mapping[capability] = snapshot[snapshot_key_for_capability(capability)]
    snapshot_mapping[module.TAKT_HOST_PROVIDER_KEY] = snapshot[
        f"agent_{module.TAKT_HOST_PROVIDER_KEY}"
    ]
    snapshot_mapping[module.TAKT_HOST_MODEL_KEY] = snapshot[
        f"agent_{module.TAKT_HOST_MODEL_KEY}"
    ]

    snapshot_profiles["profiles"][QUEUE_SNAPSHOT_PROFILE_NAME] = snapshot_mapping
    snapshot_profiles["active_profile"] = QUEUE_SNAPSHOT_PROFILE_NAME
    module.validate_profiles(snapshot_profiles)
    return snapshot_profiles


def queue_profiles(root: Path | None = None) -> dict[str, Any]:
    resolved_root = root or project_root()
    tasks = parse_tasks_file(resolved_root)
    pending = [task for task in tasks if task.get("status") == "pending"]
    if not pending:
        return load_profiles(resolved_root)

    snapped: list[dict[str, str]] = []
    unsnapped: list[str] = []
    for task in pending:
        snapshot = task_snapshot(task, resolved_root)
        if snapshot is None:
            unsnapped.append(task_display_name(task))
        else:
            snapped.append(snapshot)

    if snapped and unsnapped:
        names = ", ".join(unsnapped)
        raise ValueError(
            "Pending takt queue mixes snapped and unsnapped tasks; "
            f"re-queue or finish these tasks first: {names}"
        )
    if not snapped:
        return load_profiles(resolved_root)

    distinct_snapshots = {tuple(sorted(snapshot.items())) for snapshot in snapped}
    if len(distinct_snapshots) > 1:
        raise ValueError(
            "Pending takt queue contains multiple agent profile snapshots; "
            "run tasks separately or normalize the queue first."
        )
    return profiles_from_snapshot(snapped[0], resolved_root)


def takt_command_for_piece(
    piece: str, task: str, root: Path | None = None, profiles: dict[str, Any] | None = None
) -> list[str]:
    resolved_root = root or project_root()
    resolved_profiles = profiles if profiles is not None else load_profiles(resolved_root)
    return [
        "takt",
        "--provider",
        host_provider(resolved_root, resolved_profiles),
        "--model",
        host_model(resolved_root, resolved_profiles),
        "--piece",
        piece,
        "--task",
        task,
        "--skip-git",
        "--pipeline",
    ]


def takt_command_for_queue(
    root: Path | None = None, profiles: dict[str, Any] | None = None
) -> list[str]:
    resolved_root = root or project_root()
    resolved_profiles = profiles if profiles is not None else load_profiles(resolved_root)
    return [
        "takt",
        "--provider",
        host_provider(resolved_root, resolved_profiles),
        "--model",
        host_model(resolved_root, resolved_profiles),
        "run",
    ]


def run_piece(piece: str, task: str, root: Path | None = None) -> int:
    resolved_root = root or project_root()
    profiles = load_profiles(resolved_root)
    render_personas(resolved_root, profiles=profiles)
    return subprocess.call(
        takt_command_for_piece(piece, task, resolved_root, profiles),
        cwd=resolved_root,
    )


def run_queue(root: Path | None = None) -> int:
    resolved_root = root or project_root()
    profiles = queue_profiles(resolved_root)
    render_personas(resolved_root, profiles=profiles)
    return subprocess.call(
        takt_command_for_queue(resolved_root, profiles),
        cwd=resolved_root,
    )


def add_task(task: str | None = None, root: Path | None = None) -> int:
    resolved_root = root or project_root()
    profiles = load_profiles(resolved_root)
    command = ["takt", "add"]
    if task:
        command.append(task)

    exit_code = subprocess.call(command, cwd=resolved_root)
    if exit_code != 0:
        return exit_code

    append_snapshot_to_last_task(active_profile_snapshot(resolved_root, profiles), resolved_root)
    return 0


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Render takt personas from the active profile and run takt with host overrides."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("render-personas", help="Render runtime personas from the active profile.")
    subparsers.add_parser("host-provider", help="Print the active takt host provider.")
    subparsers.add_parser("host-model", help="Print the active takt host model.")
    add_parser = subparsers.add_parser(
        "add-task",
        help="Add a task to the takt queue and snapshot the active profile onto it.",
    )
    add_parser.add_argument("task", nargs="*", help="Task summary")

    piece_parser = subparsers.add_parser(
        "run-piece",
        help="Render personas and run a direct piece with active host overrides.",
    )
    piece_parser.add_argument("piece", help="Piece name")
    piece_parser.add_argument("task", nargs="+", help="Task summary")

    subparsers.add_parser(
        "run-queue",
        help="Render personas and run queued takt tasks with active host overrides.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv if argv is not None else sys.argv[1:])
    try:
        if args.command == "render-personas":
            render_personas()
            return 0
        if args.command == "host-provider":
            print(host_provider())
            return 0
        if args.command == "host-model":
            print(host_model())
            return 0
        if args.command == "add-task":
            joined_task = " ".join(args.task).strip() if args.task else ""
            return add_task(joined_task or None)
        if args.command == "run-piece":
            return run_piece(args.piece, " ".join(args.task))
        if args.command == "run-queue":
            return run_queue()
    except ValueError as err:
        print(str(err), file=sys.stderr)
        return 1
    raise ValueError(f"Unknown command: {args.command}")


if __name__ == "__main__":
    raise SystemExit(main())
