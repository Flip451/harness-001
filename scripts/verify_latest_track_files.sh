#!/usr/bin/env bash
set -euo pipefail

echo "--- Verify latest track files ---"
PYTHON_BIN="${PYTHON_BIN:-python3}"

latest_track="$(
  "$PYTHON_BIN" - <<'PY'
from pathlib import Path

track_root = Path("track/items")
dirs = [path for path in track_root.iterdir() if path.is_dir()] if track_root.exists() else []
if not dirs:
    raise SystemExit(0)

required_files = ("spec.md", "plan.md", "verification.md")

def track_mtime(track_dir: Path) -> float:
    mtimes = []
    for name in required_files:
        path = track_dir / name
        if path.exists():
            mtimes.append(path.stat().st_mtime)
    if not mtimes:
        mtimes.append(track_dir.stat().st_mtime)
    return max(mtimes)

latest = max(dirs, key=track_mtime)
print(latest.as_posix())
PY
)"

if [ -z "${latest_track:-}" ]; then
  echo "[OK] No tracks yet. Skipping latest-track file check."
  echo "--- verify_latest_track_files PASSED ---"
  exit 0
fi

spec_file="$latest_track/spec.md"
plan_file="$latest_track/plan.md"
verification_file="$latest_track/verification.md"

if [ ! -f "$spec_file" ]; then
  echo "[ERROR] Latest track is missing spec.md: $spec_file"
  exit 1
fi

if [ ! -f "$plan_file" ]; then
  echo "[ERROR] Latest track is missing plan.md: $plan_file"
  exit 1
fi

if [ ! -f "$verification_file" ]; then
  echo "[ERROR] Latest track is missing verification.md: $verification_file"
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

if [ ! -s "$verification_file" ]; then
  echo "[ERROR] Latest track verification.md is empty: $verification_file"
  exit 1
fi

echo "[OK] Latest track has non-empty spec.md, plan.md, and verification.md: $latest_track"
echo "--- verify_latest_track_files PASSED ---"
