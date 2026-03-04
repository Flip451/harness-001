#!/usr/bin/env bash
set -euo pipefail

echo "--- Layer Dependency Check (Direct Dependencies Only) ---"

FAILED=0
PYTHON_BIN="${PYTHON_BIN:-python3}"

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
    if [ -z "$forbidden" ]; then
        echo "  [OK] No prohibited direct dependencies found."
        return 0
    fi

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

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
    echo "[ERROR] Python interpreter not found: $PYTHON_BIN"
    exit 1
fi

while IFS=$'\t' read -r target forbidden; do
    [ -z "$target" ] && continue
    check_no_direct_dependency "$target" "$forbidden"
done < <("$PYTHON_BIN" scripts/architecture_rules.py direct-checks)

if [ "$FAILED" -eq 1 ]; then
    echo "--- Check FAILED ---"
    exit 1
fi

echo "--- Check PASSED ---"
