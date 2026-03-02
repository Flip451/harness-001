#!/usr/bin/env bash
set -euo pipefail

TECH_STACK_FILE="track/tech-stack.md"
TRACK_ROOT="track/items"
TEMPLATE_DEV_MARKER_FILE=".track-template-dev"

echo "--- Verify tech stack readiness ---"

if [ ! -f "$TECH_STACK_FILE" ]; then
  echo "[ERROR] Missing tech stack file: $TECH_STACK_FILE"
  exit 1
fi

template_dev_mode=0
if [ "${TRACK_TEMPLATE_DEV:-0}" = "1" ]; then
  template_dev_mode=1
fi
if [ -f "$TEMPLATE_DEV_MARKER_FILE" ]; then
  template_dev_mode=1
fi

has_tracks=0
if find "$TRACK_ROOT" -mindepth 1 -maxdepth 1 -type d 2>/dev/null | grep -q .; then
  has_tracks=1
fi

if [ "$template_dev_mode" -eq 1 ] && [ "$has_tracks" -eq 0 ]; then
  echo "[OK] Template development mode is enabled and no track directories were found. Skipping tech stack TODO check."
  exit 0
fi

# Detect unresolved structured placeholders while ignoring instructional prose
# that mentions `TODO:` in the introduction.
unresolved_lines=$(
  rg -n '^\s*(-|\||理由:).*\`TODO:' "$TECH_STACK_FILE" || true
)

if [ -n "$unresolved_lines" ]; then
  echo "[ERROR] Unresolved tech stack TODOs found in $TECH_STACK_FILE:"
  echo "$unresolved_lines" | sed 's/^/  /'
  exit 1
fi

echo "[OK] Tech stack has no blocking TODO placeholders."
