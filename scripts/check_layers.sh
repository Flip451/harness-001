#!/usr/bin/env bash
set -euo pipefail

echo "--- Layer Dependency Check (Direct Dependencies Only) ---"

FAILED=0

if ! command -v cargo >/dev/null 2>&1; then
    echo "[ERROR] cargo not found."
    exit 1
fi

check_no_direct_dependency() {
    local target=$1
    local forbidden=$2

    if ! cargo metadata --format-version 1 --no-deps | grep -q "\"name\":\"${target}\""; then
        echo "Checking $target..."
        echo "  [ERROR] required crate '$target' not found in workspace."
        FAILED=1
        return 0
    fi

    echo "Checking $target..."
    local result
    result=$(cargo tree -p "$target" --depth 1 --prefix none --no-dedupe | grep -E "^($forbidden) v" || true)

    if [ -n "$result" ]; then
        echo "  [ERROR] $target has prohibited DIRECT dependencies:"
        echo "$result" | sed 's/^/    /'
        FAILED=1
    else
        echo "  [OK] No prohibited direct dependencies found."
    fi
}

DOMAIN_CRATE="${DOMAIN_CRATE:-domain}"
USECASE_CRATE="${USECASE_CRATE:-usecase}"
INFRA_CRATE="${INFRA_CRATE:-infrastructure}"
API_CRATE="${API_CRATE:-api}"
SERVER_CRATE="${SERVER_CRATE:-server}"

check_no_direct_dependency "$DOMAIN_CRATE" "$USECASE_CRATE|$INFRA_CRATE|$API_CRATE|$SERVER_CRATE"
check_no_direct_dependency "$USECASE_CRATE" "$INFRA_CRATE|$API_CRATE|$SERVER_CRATE"
check_no_direct_dependency "$API_CRATE" "$INFRA_CRATE|$SERVER_CRATE|$DOMAIN_CRATE"
check_no_direct_dependency "$INFRA_CRATE" "$API_CRATE|$SERVER_CRATE"

if [ "$FAILED" -eq 1 ]; then
    echo "--- Check FAILED ---"
    exit 1
fi

echo "--- Check PASSED ---"
