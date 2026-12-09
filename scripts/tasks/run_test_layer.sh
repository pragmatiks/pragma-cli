#!/usr/bin/env bash
set -euo pipefail

[ -d "tests/$1" ] || { echo "No $1 tests under tests/$1." >&2; exit 1; }
COVERAGE_FILE=".coverage.$1" uv run --locked ${PRAGMA_SDK_DIRECTORY:+--with-editable "$PRAGMA_SDK_DIRECTORY"} \
  python -m pytest --cov --cov-context=test --cov-report= \
  --run-ceiling-seconds="$2" "tests/$1"
uv run --locked python scripts/check_test_redundancy.py ".coverage.$1"
