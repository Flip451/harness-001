#!/usr/bin/env bash
set -euo pipefail

FAILED=0

require_line() {
  local file=$1
  local pattern=$2
  local label=$3
  if ! rg -q --fixed-strings "$pattern" "$file"; then
    echo "[ERROR] Missing in $file: $label"
    FAILED=1
  else
    echo "[OK] $file: $label"
  fi
}

echo "--- Verify orchestra guardrails ---"

SETTINGS=".claude/settings.json"

if [ ! -f "$SETTINGS" ]; then
  echo "[ERROR] Missing settings file: $SETTINGS"
  exit 1
fi

# Hook connections that were previously advisory-only.
require_line "$SETTINGS" '.claude/hooks/agent-router.py' 'agent-router hook'
require_line "$SETTINGS" '.claude/hooks/check-codex-before-write.py' 'codex-before-write hook'
require_line "$SETTINGS" '.claude/hooks/suggest-gemini-research.py' 'gemini-research hook'
require_line "$SETTINGS" '.claude/hooks/block-direct-git-commit.py' 'direct git commit block hook'
require_line "$SETTINGS" '.claude/hooks/error-to-codex.py' 'error-to-codex hook'
require_line "$SETTINGS" '.claude/hooks/post-test-analysis.py' 'post-test-analysis hook'
require_line "$SETTINGS" '.claude/hooks/lint-on-save.py' 'lint-on-save hook'
require_line "$SETTINGS" '.claude/hooks/post-implementation-review.py' 'post-implementation-review hook'

# Delegation runtime capabilities.
require_line "$SETTINGS" 'Bash(codex:*)' 'codex permission'
require_line "$SETTINGS" 'Bash(gemini:*)' 'gemini permission'
require_line "$SETTINGS" 'Bash(takt:*)' 'takt permission'
require_line "$SETTINGS" '"CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS": "1"' 'agent teams enabled'
require_line "$SETTINGS" 'Bash(git commit:*)' 'direct git commit denied'

# Minimum agent definitions.
agent_count=$(find .claude/agents -maxdepth 1 -type f -name '*.md' | wc -l | tr -d ' ')
if [ "$agent_count" -lt 2 ]; then
  echo "[ERROR] Expected at least 2 agent definitions in .claude/agents, found: $agent_count"
  FAILED=1
else
  echo "[OK] .claude/agents has $agent_count markdown definitions."
fi

if [ "$FAILED" -ne 0 ]; then
  echo "--- verify_orchestra_guardrails FAILED ---"
  exit 1
fi

echo "--- verify_orchestra_guardrails PASSED ---"
