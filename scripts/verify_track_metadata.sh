#!/usr/bin/env bash
set -euo pipefail

echo "--- Verify track metadata ---"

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
  metadata_check_output=$(python3 - "$metadata_file" <<'PY'
import json
import sys
from pathlib import Path

path = sys.argv[1]
track_dir_name = Path(path).parent.name

try:
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
except json.JSONDecodeError:
    print("INVALID_JSON")
    raise SystemExit(1)

required = ["id", "title", "status", "created_at", "updated_at"]
missing = [key for key in required if key not in data]
if missing:
    print("MISSING_KEYS " + " ".join(missing))
    raise SystemExit(2)

string_fields = ["id", "title", "status", "created_at", "updated_at"]
invalid_strings = [
    key for key in string_fields
    if not isinstance(data.get(key), str) or not data[key].strip()
]
if invalid_strings:
    print("INVALID_STRINGS " + " ".join(invalid_strings))
    raise SystemExit(3)

allowed_statuses = {"planned", "in_progress", "done", "blocked", "cancelled"}
if data["status"] not in allowed_statuses:
    print("INVALID_STATUS " + data["status"])
    raise SystemExit(4)

if data["id"] != track_dir_name:
    print(f"ID_MISMATCH {data['id']} {track_dir_name}")
    raise SystemExit(5)

raise SystemExit(0)
PY
)
  metadata_status=$?
  set -e

  if [ "$metadata_status" -ne 0 ]; then
    case "$metadata_check_output" in
      INVALID_JSON)
        echo "  [ERROR] Invalid JSON: $metadata_file"
        ;;
      MISSING_KEYS*)
        missing_keys=${metadata_check_output#MISSING_KEYS }
        for key in $missing_keys; do
          echo "  [ERROR] Missing key '$key' in $metadata_file"
        done
        ;;
      INVALID_STRINGS*)
        invalid_keys=${metadata_check_output#INVALID_STRINGS }
        for key in $invalid_keys; do
          echo "  [ERROR] Key '$key' must be a non-empty string in $metadata_file"
        done
        ;;
      INVALID_STATUS*)
        invalid_status=${metadata_check_output#INVALID_STATUS }
        echo "  [ERROR] Invalid status '$invalid_status' in $metadata_file"
        ;;
      ID_MISMATCH*)
        mismatch_payload=${metadata_check_output#ID_MISMATCH }
        metadata_id=${mismatch_payload% *}
        expected_id=${mismatch_payload##* }
        echo "  [ERROR] metadata id '$metadata_id' does not match directory '$expected_id' in $metadata_file"
        ;;
      *)
        echo "  [ERROR] Failed to validate metadata file: $metadata_file"
        ;;
    esac
    FAILED=1
    continue
  fi

  for key in id title status created_at updated_at; do
    echo "  [OK] $key present"
  done
done

if [ "$FAILED" -ne 0 ]; then
  echo "--- verify_track_metadata FAILED ---"
  exit 1
fi

echo "--- verify_track_metadata PASSED ---"
