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

require_file() {
  local file=$1
  local label=$2
  if [ ! -f "$file" ]; then
    echo "[ERROR] Missing file: $file ($label)"
    FAILED=1
  else
    echo "[OK] $file exists: $label"
  fi
}

echo "--- Verify architecture docs sync ---"

CONVENTIONS_DIR="project-docs/conventions"
CONVENTIONS_README="$CONVENTIONS_DIR/README.md"

# Cargo workspace members (source of truth)
require_line "Cargo.toml" '"libs/domain"' 'workspace member libs/domain'
require_line "Cargo.toml" '"libs/usecase"' 'workspace member libs/usecase'
require_line "Cargo.toml" '"libs/infrastructure"' 'workspace member libs/infrastructure'
require_line "Cargo.toml" '"apps/api"' 'workspace member apps/api'
require_line "Cargo.toml" '"apps/server"' 'workspace member apps/server'

# deny layer enforcement
require_line "deny.toml" 'crate = "infrastructure"' 'deny rule infrastructure'
require_line "deny.toml" 'crate = "api"' 'deny rule api'
require_line "deny.toml" 'crate = "usecase"' 'deny rule usecase'
require_line "deny.toml" 'crate = "domain"' 'deny rule domain'

# layer check script defaults
require_line "scripts/check_layers.sh" 'DOMAIN_CRATE="${DOMAIN_CRATE:-domain}"' 'domain default'
require_line "scripts/check_layers.sh" 'USECASE_CRATE="${USECASE_CRATE:-usecase}"' 'usecase default'
require_line "scripts/check_layers.sh" 'INFRA_CRATE="${INFRA_CRATE:-infrastructure}"' 'infrastructure default'
require_line "scripts/check_layers.sh" 'API_CRATE="${API_CRATE:-api}"' 'api default'
require_line "scripts/check_layers.sh" 'SERVER_CRATE="${SERVER_CRATE:-server}"' 'server default'

# docs alignment
if [ -f "$CONVENTIONS_README" ]; then
  echo "[INFO] project conventions detected; validating conventions docs"
  if ! python3 scripts/convention_docs.py verify-index; then
    echo "[ERROR] $CONVENTIONS_README index is out of sync"
    FAILED=1
  else
    echo "[OK] $CONVENTIONS_README index is in sync"
  fi
  require_line "CLAUDE.md" 'project-docs/conventions/' 'CLAUDE project conventions reference'
  require_line ".codex/instructions.md" 'project-docs/conventions/' 'Codex project conventions reference'
  require_line "DEVELOPER_AI_WORKFLOW.md" 'project-docs/conventions/' 'developer workflow project conventions reference'
  require_line "docs/README.md" 'project-docs/conventions/' 'docs README project conventions reference'
  require_file ".claude/commands/conventions/add.md" 'conventions add command'
elif find "$CONVENTIONS_DIR" -maxdepth 1 -type f -name '*.md' ! -name 'README.md' 2>/dev/null | grep -q .; then
  echo "[ERROR] $CONVENTIONS_DIR contains convention documents but is missing $CONVENTIONS_README"
  FAILED=1
else
  echo "[INFO] project conventions not bootstrapped; skipping conventions-specific checks"
fi
require_line "track/tech-stack.md" 'libs/domain' 'tech-stack workspace map domain'
require_line "track/tech-stack.md" 'libs/usecase' 'tech-stack workspace map usecase'
require_line "track/tech-stack.md" 'libs/infrastructure' 'tech-stack workspace map infrastructure'
require_line "track/tech-stack.md" 'apps/api' 'tech-stack workspace map api'
require_line "track/tech-stack.md" 'apps/server' 'tech-stack workspace map server'
require_line "track/workflow.md" '`cargo make check-layers` passes' 'workflow quality gate'
require_line "track/workflow.md" '`cargo make verify-plan-progress` passes' 'workflow track gate'
require_line "track/workflow.md" '`cargo make verify-track-metadata` passes' 'workflow metadata gate'
require_line "track/workflow.md" '`cargo make verify-tech-stack` passes' 'workflow tech-stack gate'
require_line "track/workflow.md" '`cargo make scripts-selftest` passes' 'workflow scripts selftest gate'
require_line "track/workflow.md" '`cargo make hooks-selftest` passes' 'workflow hooks selftest gate'
require_line "track/workflow.md" '`cargo make machete` passes' 'workflow machete gate'
require_line "track/workflow.md" '`cargo make verify-orchestra` passes' 'workflow orchestra gate'
require_line "track/workflow.md" '`cargo make verify-latest-track` passes' 'workflow latest-track gate'
require_line "track/workflow.md" '/track:revert' 'workflow revert command'
require_line "track/workflow.md" 'D[Infra Layer] --> C' 'workflow mermaid dependency direction'
require_line "track/code_styleguides/rust.md" 'apps/' 'styleguide workspace section'
require_line "track/code_styleguides/rust.md" 'libs/' 'styleguide workspace section'
require_line "CLAUDE.md" 'apps/' 'CLAUDE workspace tree'
require_line "CLAUDE.md" 'libs/' 'CLAUDE workspace tree'
require_line "TAKT_TRACK_TRACEABILITY.md" '役割分担（固定）' 'traceability role section'
require_line "TAKT_TRACK_TRACEABILITY.md" 'scripts-selftest-local' 'traceability scripts selftest gate'
require_line "TAKT_TRACK_TRACEABILITY.md" 'hooks-selftest-local' 'traceability hooks selftest gate'
require_line "TAKT_TRACK_TRACEABILITY.md" 'verify-latest-track-local' 'traceability latest-track gate'
require_line "TAKT_TRACK_TRACEABILITY.md" 'cargo make ci' 'traceability ci overview'
require_line "DEVELOPER_AI_WORKFLOW.md" 'cargo make verify-orchestra' 'workflow orchestra guardrail'
require_line "DEVELOPER_AI_WORKFLOW.md" 'cargo make verify-track-metadata' 'workflow metadata guardrail'
require_line "DEVELOPER_AI_WORKFLOW.md" 'cargo make verify-tech-stack' 'workflow tech-stack guardrail'
require_line "DEVELOPER_AI_WORKFLOW.md" 'cargo make verify-latest-track' 'workflow latest-track guardrail'
require_line "DEVELOPER_AI_WORKFLOW.md" '/track:revert' 'developer workflow revert command'
require_line "DEVELOPER_AI_WORKFLOW.md" 'cargo make scripts-selftest' 'developer workflow scripts selftest gate'
require_line "DEVELOPER_AI_WORKFLOW.md" 'cargo make hooks-selftest' 'developer workflow hooks selftest gate'
require_line "DEVELOPER_AI_WORKFLOW.md" 'cargo make machete' 'developer workflow machete gate'

if [ "$FAILED" -ne 0 ]; then
  echo "--- verify_architecture_docs FAILED ---"
  exit 1
fi

echo "--- verify_architecture_docs PASSED ---"
