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

# Hook connections that are executed via local Python scripts.
require_line "$SETTINGS" '.claude/hooks/agent-router.py' 'agent-router hook'
require_line "$SETTINGS" '.claude/hooks/check-codex-before-write.py' 'codex-before-write hook'
require_line "$SETTINGS" '.claude/hooks/suggest-gemini-research.py' 'gemini-research hook'
require_line "$SETTINGS" '.claude/hooks/block-direct-git-ops.py' 'direct git ops block hook'
require_line "$SETTINGS" '.claude/hooks/error-to-codex.py' 'error-to-codex hook'
require_line "$SETTINGS" '.claude/hooks/post-test-analysis.py' 'post-test-analysis hook'
require_line "$SETTINGS" '.claude/hooks/check-codex-after-plan.py' 'codex-after-plan hook'
require_line "$SETTINGS" '.claude/hooks/log-cli-tools.py' 'log-cli-tools hook'
require_line "$SETTINGS" '.claude/hooks/lint-on-save.py' 'lint-on-save hook'
require_line "$SETTINGS" '.claude/hooks/post-implementation-review.py' 'post-implementation-review hook'

# Delegation runtime capabilities.
require_line "$SETTINGS" 'Bash(codex:*)' 'codex permission'
require_line "$SETTINGS" 'Bash(gemini:*)' 'gemini permission'
require_line "$SETTINGS" '"CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS": "1"' 'agent teams enabled'
require_line "$SETTINGS" 'Bash(cargo make architecture-rules-verify-sync:*)' 'architecture rules wrapper permission'
require_line "$SETTINGS" 'Bash(cargo make conventions-add:*)' 'convention docs wrapper permission'
require_line "$SETTINGS" 'Bash(cargo make guides-add:*)' 'external guides wrapper permission'
require_line "$SETTINGS" 'Bash(cargo make takt-failure-report:*)' 'takt failure report wrapper permission'
require_line "$SETTINGS" 'Bash(cargo make ci:*)' 'cargo make ci permission'
require_line "$SETTINGS" 'Bash(cargo make build-tools:*)' 'cargo make build-tools permission'
require_line "$SETTINGS" 'Bash(cargo make takt-full-cycle:*)' 'cargo make takt-full-cycle permission'
require_line "$SETTINGS" 'Bash(cargo make note:*)' 'cargo make note permission'

# Verify that git add and git commit are NOT in the allow list.
# Both are routed through cargo make add / cargo make commit (enforced by the hook).
# Bash(git:*) would silently allow all git subcommands; granular read-only entries are used instead.
for forbidden in \
  '"Bash(git:*)"' \
  '"Bash(git add:*)"' \
  '"Bash(git commit:*)"' \
  '"Bash(git remote:*)"' \
  '"Bash(git tag:*)"' \
  '"Bash(cat:*)"' \
  '"Bash(ls:*)"' \
  '"Bash(find:*)"' \
  '"Bash(grep:*)"' \
  '"Bash(head:*)"' \
  '"Bash(tail:*)"' \
  '"Bash(wc:*)"' \
  '"Bash(sort:*)"' \
  '"Bash(uniq:*)"' \
  '"Bash(diff:*)"' \
  '"Bash(echo:*)"' \
  '"Bash(pwd:*)"' \
  '"Bash(cd:*)"' \
  '"Bash(mkdir:*)"' \
  '"Bash(touch:*)"' \
  '"Bash(cp:*)"' \
  '"Bash(mv:*)"' \
  '"Bash(chmod:*)"' \
  '"Bash(cargo:*)"' \
  '"Bash(takt:*)"' \
  '"Bash(docker:*)"' \
  '"Bash(docker-compose:*)"' \
  '"Bash(rustup:*)"' \
  '"Bash(rustfmt:*)"' \
  '"Bash(jq:*)"' \
  '"Bash(sed:*)"' \
  '"Bash(awk:*)"' \
  '"Bash(env:*)"' \
  '"Bash(xargs:*)"' \
  '"Bash(python3:*)"' \
  '"Bash(pytest:*)"' \
  '"Bash(python3 scripts/architecture_rules.py:*)"' \
  '"Bash(python3 scripts/convention_docs.py:*)"' \
  '"Bash(python3 scripts/external_guides.py:*)"' \
  '"Bash(python3 scripts/takt_failure_report.py:*)"' \
; do
  if rg -qF "$forbidden" "$SETTINGS"; then
    echo "[ERROR] $SETTINGS contains $forbidden — direct git staging/commit would be silently allowed"
    FAILED=1
  else
    echo "[OK] $SETTINGS: $forbidden absent"
  fi
done
# Read-only git operations should still be permitted.
require_line "$SETTINGS" 'Bash(git status:*)' 'git status permission'
require_line "$SETTINGS" 'Bash(git diff:*)' 'git diff permission'
require_line "$SETTINGS" 'Bash(git log:*)' 'git log permission'
require_line "$SETTINGS" 'Bash(git branch:*)' 'git branch permission (create/rename)'

# Guarded staging/commit paths should be permitted via cargo make wrappers.
require_line "$SETTINGS" 'Bash(cargo make add:*)' 'cargo make add permission'
require_line "$SETTINGS" 'Bash(cargo make commit:*)' 'cargo make commit permission'

# Private local tasks must not be invokable directly from host shell.
require_line "$SETTINGS" 'Bash(cargo make --allow-private:*)' 'host allow-private deny rule'

# Verify the hard-block hook file exists and blocks both git add and git commit.
BLOCK_HOOK=".claude/hooks/block-direct-git-ops.py"
if [ ! -f "$BLOCK_HOOK" ]; then
  echo "[ERROR] Missing hard-block hook: $BLOCK_HOOK"
  FAILED=1
else
  if ! rg -q 'sys\.exit\(2\)' "$BLOCK_HOOK"; then
    echo "[ERROR] $BLOCK_HOOK does not use sys.exit(2) - hard block not enforced"
    FAILED=1
  else
    echo "[OK] $BLOCK_HOOK: hard block via sys.exit(2) confirmed"
  fi
  if ! rg -q 'GIT_ADD_MESSAGE' "$BLOCK_HOOK"; then
    echo "[ERROR] $BLOCK_HOOK does not block git add"
    FAILED=1
  else
    echo "[OK] $BLOCK_HOOK: git add block confirmed"
  fi
  if ! rg -q 'GIT_COMMIT_MESSAGE' "$BLOCK_HOOK"; then
    echo "[ERROR] $BLOCK_HOOK does not block git commit"
    FAILED=1
  else
    echo "[OK] $BLOCK_HOOK: git commit block confirmed"
  fi
  if ! rg -q 'GIT_BRANCH_DELETE_MESSAGE' "$BLOCK_HOOK"; then
    echo "[ERROR] $BLOCK_HOOK does not block git branch delete"
    FAILED=1
  else
    echo "[OK] $BLOCK_HOOK: git branch delete block confirmed"
  fi
fi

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
