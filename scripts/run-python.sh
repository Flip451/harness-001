#!/usr/bin/env bash
set -euo pipefail

version_check='import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)'

candidates=()

if [[ -n "${PYTHON_BIN:-}" ]]; then
  candidates+=("${PYTHON_BIN}")
fi

if command -v python3 >/dev/null 2>&1; then
  candidates+=("python3")
fi

# Use default fallback only when the env var is truly unset.
# Setting PYTHON_FALLBACK_BIN="" intentionally disables fallback.
fallback_bin="${PYTHON_FALLBACK_BIN-/usr/bin/python3}"
if [[ -n "${fallback_bin}" ]]; then
  candidates+=("${fallback_bin}")
fi

for candidate in "${candidates[@]}"; do
  if [[ -z "${candidate}" ]]; then
    continue
  fi
  if "${candidate}" -c "${version_check}" >/dev/null 2>&1; then
    exec "${candidate}" "$@"
  fi
done

echo "error: Python 3.10+ interpreter not found. Set PYTHON_BIN or install python3 on PATH." >&2
exit 1
