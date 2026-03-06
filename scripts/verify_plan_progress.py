#!/usr/bin/env python3
"""
Verify track plan task state formatting.
"""

from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

TASK_LINE_RE = re.compile(r"^\s*(?:[-*]|\d+\.)\s+\[(?P<state>[^\]])\]\s+(?P<body>.+)$")
DONE_STATES = {"x", "X"}
IN_PROGRESS_STATE = "~"
TODO_STATE = " "


@dataclass(frozen=True)
class PlanValidationConfig:
    max_in_progress: int | None


def project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def load_config() -> PlanValidationConfig:
    raw_max = os.environ.get("TRACK_PLAN_MAX_IN_PROGRESS", "").strip()
    if not raw_max:
        return PlanValidationConfig(max_in_progress=None)
    try:
        value = int(raw_max)
    except ValueError as err:
        raise ValueError("TRACK_PLAN_MAX_IN_PROGRESS must be an integer") from err
    if value < 0:
        raise ValueError("TRACK_PLAN_MAX_IN_PROGRESS must be >= 0")
    return PlanValidationConfig(max_in_progress=value)


def track_dirs(root: Path | None = None) -> list[Path]:
    repo_root = root or project_root()
    track_root = repo_root / "track" / "items"
    if not track_root.exists():
        return []
    return sorted(path for path in track_root.iterdir() if path.is_dir())


def parse_task_lines(plan_text: str) -> tuple[list[tuple[int, str]], int]:
    invalid_lines: list[tuple[int, str]] = []
    in_progress_count = 0
    for line_number, line in enumerate(plan_text.splitlines(), start=1):
        match = TASK_LINE_RE.match(line)
        if match is None:
            continue
        state = match.group("state")
        if state == IN_PROGRESS_STATE:
            in_progress_count += 1
            continue
        if state == TODO_STATE or state in DONE_STATES:
            continue
        invalid_lines.append((line_number, line))
    return invalid_lines, in_progress_count


def validate_track(dir_path: Path, config: PlanValidationConfig) -> list[str]:
    errors: list[str] = []
    spec_file = dir_path / "spec.md"
    plan_file = dir_path / "plan.md"

    if not spec_file.is_file():
        errors.append(f"  [ERROR] Missing spec: {spec_file.as_posix()}")
    if not plan_file.is_file():
        errors.append(f"  [ERROR] Missing plan: {plan_file.as_posix()}")
        return errors

    invalid_lines, in_progress_count = parse_task_lines(plan_file.read_text(encoding="utf-8"))
    if invalid_lines:
        errors.append(f"  [ERROR] Invalid task state format in {plan_file.as_posix()}:")
        errors.extend(f"    {line_number}:{line}" for line_number, line in invalid_lines)
    else:
        errors.append("  [OK] Task state format is valid.")

    if config.max_in_progress is not None and in_progress_count > config.max_in_progress:
        errors.append(
            f"  [ERROR] Too many in-progress tasks ([~]) found: {in_progress_count} "
            f"(max {config.max_in_progress})"
        )
    else:
        errors.append(f"  [OK] In-progress task count is acceptable: {in_progress_count}")
    return errors


def main(argv: list[str] | None = None) -> int:
    _ = argv
    print("--- Verify plan progress consistency ---")
    try:
        config = load_config()
    except ValueError as err:
        print(f"[ERROR] {err}")
        return 1

    dirs = track_dirs()
    if not dirs:
        print("[OK] No track directories found. Skipping progress checks.")
        return 0

    failed = False
    for dir_path in dirs:
        print(f"Checking track: {dir_path.as_posix()}")
        for line in validate_track(dir_path, config):
            print(line)
            if "[ERROR]" in line:
                failed = True

    if failed:
        print("--- verify_plan_progress FAILED ---")
        return 1

    print("--- verify_plan_progress PASSED ---")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
