#!/usr/bin/env bash
set -euo pipefail

echo "--- Verify plan progress consistency ---"

FAILED=0
TASK_LIST_PREFIX='(?:[-*]|\d+\.)'

mapfile -t TRACK_DIRS < <(find track/items -mindepth 1 -maxdepth 1 -type d | sort)

if [ "${#TRACK_DIRS[@]}" -eq 0 ]; then
  echo "[OK] No track directories found. Skipping progress checks."
  exit 0
fi

for dir in "${TRACK_DIRS[@]}"; do
  spec_file="$dir/spec.md"
  plan_file="$dir/plan.md"

  echo "Checking track: $dir"

  if [ ! -f "$spec_file" ]; then
    echo "  [ERROR] Missing spec: $spec_file"
    FAILED=1
  fi
  if [ ! -f "$plan_file" ]; then
    echo "  [ERROR] Missing plan: $plan_file"
    FAILED=1
    continue
  fi

  # Only validate markdown task lines that look like task list items.
  # Allowed forms:
  # - [ ] ...
  # - [~] ...
  # - [x] ...
  # - [x] <7-40-hex-hash> ...
  # 1. [ ] ...
  # 1. [~] ...
  # 1. [x] ...
  # 1. [x] <7-40-hex-hash> ...
  invalid_lines=$(
    rg -n "^\s*${TASK_LIST_PREFIX}\s+\[[^]]+\]\s+" "$plan_file" \
      | rg -v "^\d+:\s*${TASK_LIST_PREFIX}\s+\[( |~)\]\s+|^\d+:\s*${TASK_LIST_PREFIX}\s+\[x\](\s+[0-9a-f]{7,40})?(\s|$)" \
      || true
  )
  if [ -n "$invalid_lines" ]; then
    echo "  [ERROR] Invalid task state format in $plan_file:"
    echo "$invalid_lines" | sed 's/^/    /'
    FAILED=1
  else
    echo "  [OK] Task state format is valid."
  fi

  in_progress_count=$( (rg -n "^\s*${TASK_LIST_PREFIX}\s+\[~\]\s+" "$plan_file" || true) | wc -l | tr -d ' ')
  if [ "$in_progress_count" -gt 1 ]; then
    echo "  [ERROR] Multiple in-progress tasks ([~]) found: $in_progress_count"
    FAILED=1
  else
    echo "  [OK] In-progress task count is acceptable: $in_progress_count"
  fi
done

if [ "$FAILED" -ne 0 ]; then
  echo "--- verify_plan_progress FAILED ---"
  exit 1
fi

echo "--- verify_plan_progress PASSED ---"
