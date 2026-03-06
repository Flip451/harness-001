#!/usr/bin/env python3
"""
Verify each track has required metadata.json keys.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REQUIRED_FIELDS = ["id", "title", "status", "created_at", "updated_at"]
ALLOWED_STATUSES = {"planned", "in_progress", "done", "blocked", "cancelled"}


def project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def validate_metadata(metadata_file: Path) -> list[str]:
    """Return a list of result lines for one metadata.json file.

    Lines prefixed with ``[ERROR]`` indicate failures; ``[OK]`` indicates success.
    Mirrors the early-exit behaviour of the original shell script so that the
    first failing check stops further validation for that file.
    """
    track_dir_name = metadata_file.parent.name

    try:
        with open(metadata_file, encoding="utf-8") as handle:
            data = json.load(handle)
    except json.JSONDecodeError:
        return [f"  [ERROR] Invalid JSON: {metadata_file}"]

    missing = [key for key in REQUIRED_FIELDS if key not in data]
    if missing:
        return [f"  [ERROR] Missing key '{key}' in {metadata_file}" for key in missing]

    invalid_strings = [
        key for key in REQUIRED_FIELDS
        if not isinstance(data.get(key), str) or not data[key].strip()
    ]
    if invalid_strings:
        return [
            f"  [ERROR] Key '{key}' must be a non-empty string in {metadata_file}"
            for key in invalid_strings
        ]

    errors: list[str] = []
    if data["status"] not in ALLOWED_STATUSES:
        errors.append(f"  [ERROR] Invalid status '{data['status']}' in {metadata_file}")
    if data["id"] != track_dir_name:
        errors.append(
            f"  [ERROR] metadata id '{data['id']}' does not match directory "
            f"'{track_dir_name}' in {metadata_file}"
        )

    if errors:
        return errors

    return [f"  [OK] {key} present" for key in REQUIRED_FIELDS]


def main(argv: list[str] | None = None) -> int:
    _ = argv
    root = project_root()
    print("--- Verify track metadata ---")

    track_root = root / "track" / "items"
    if not track_root.is_dir():
        print("[OK] No track directories found. Skipping metadata checks.")
        return 0

    track_dirs = sorted(p for p in track_root.iterdir() if p.is_dir())
    if not track_dirs:
        print("[OK] No track directories found. Skipping metadata checks.")
        return 0

    failed = False
    for dir_path in track_dirs:
        metadata_file = dir_path / "metadata.json"
        print(f"Checking track metadata: {dir_path.relative_to(root)}")
        if not metadata_file.is_file():
            print(f"  [ERROR] Missing metadata.json: {metadata_file.relative_to(root)}")
            failed = True
            continue
        lines = validate_metadata(metadata_file)
        for line in lines:
            print(line)
        if any("[ERROR]" in line for line in lines):
            failed = True

    if failed:
        print("--- verify_track_metadata FAILED ---")
        return 1
    print("--- verify_track_metadata PASSED ---")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
