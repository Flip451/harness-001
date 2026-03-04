#!/usr/bin/env bash
set -euo pipefail

echo "--- Verify track metadata ---"
PYTHON_BIN="${PYTHON_BIN:-python3}"

mapfile -t TRACK_DIRS < <(find track/items -mindepth 1 -maxdepth 1 -type d | sort)

if [ "${#TRACK_DIRS[@]}" -eq 0 ]; then
  echo "[OK] No track directories found. Skipping metadata checks."
  exit 0
fi

FAILED=0

for dir in "${TRACK_DIRS[@]}"; do
  metadata_file="$dir/metadata.json"
  echo "Checking track metadata: $dir"

  if [ ! -f "$metadata_file" ]; then
    echo "  [ERROR] Missing metadata.json: $metadata_file"
    FAILED=1
    continue
  fi

  set +e
  "$PYTHON_BIN" - "$metadata_file" <<'PY'
import json
import sys
from pathlib import Path

path = sys.argv[1]
track_dir_name = Path(path).parent.name

try:
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
except json.JSONDecodeError:
    print(f"  [ERROR] Invalid JSON: {path}")
    raise SystemExit(1)

required = ["id", "title", "status", "created_at", "updated_at"]
missing = [key for key in required if key not in data]
if missing:
    for key in missing:
        print(f"  [ERROR] Missing key '{key}' in {path}")
    raise SystemExit(2)

string_fields = ["id", "title", "status", "created_at", "updated_at"]
invalid_strings = [
    key for key in string_fields
    if not isinstance(data.get(key), str) or not data[key].strip()
]
if invalid_strings:
    for key in invalid_strings:
        print(f"  [ERROR] Key '{key}' must be a non-empty string in {path}")
    raise SystemExit(3)

allowed_statuses = {"planned", "in_progress", "done", "blocked", "cancelled"}
if data["status"] not in allowed_statuses:
    print(f"  [ERROR] Invalid status '{data['status']}' in {path}")
    raise SystemExit(4)

if data["id"] != track_dir_name:
    print(f"  [ERROR] metadata id '{data['id']}' does not match directory '{track_dir_name}' in {path}")
    raise SystemExit(5)

for key in required:
    print(f"  [OK] {key} present")
raise SystemExit(0)
PY
  metadata_status=$?
  set -e

  if [ "$metadata_status" -ne 0 ]; then
    FAILED=1
    continue
  fi
done

if [ "$FAILED" -ne 0 ]; then
  echo "--- verify_track_metadata FAILED ---"
  exit 1
fi

echo "--- verify_track_metadata PASSED ---"
