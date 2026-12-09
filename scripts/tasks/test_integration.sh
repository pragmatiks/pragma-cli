#!/usr/bin/env bash
set -euo pipefail

exec "$(dirname "$0")/run_test_layer.sh" integration 120
