#!/usr/bin/env bash
set -euo pipefail

echo "--- Verify latest track files ---"

latest_track="$(find conductor/tracks -mindepth 1 -maxdepth 1 -type d -printf '%T@ %p\n' 2>/dev/null | sort -nr | head -n1 | awk '{print $2}')"

if [ -z "${latest_track:-}" ]; then
  echo "[OK] No tracks yet. Skipping latest-track file check."
  exit 0
fi

spec_file="$latest_track/spec.md"
plan_file="$latest_track/plan.md"

if [ ! -f "$spec_file" ]; then
  echo "[ERROR] Latest track is missing spec.md: $spec_file"
  exit 1
fi

if [ ! -f "$plan_file" ]; then
  echo "[ERROR] Latest track is missing plan.md: $plan_file"
  exit 1
fi

if [ ! -s "$spec_file" ]; then
  echo "[ERROR] Latest track spec.md is empty: $spec_file"
  exit 1
fi

if [ ! -s "$plan_file" ]; then
  echo "[ERROR] Latest track plan.md is empty: $plan_file"
  exit 1
fi

echo "[OK] Latest track has non-empty spec.md and plan.md: $latest_track"
