#!/usr/bin/env bash
# Compare the cache layout against the shared-table renderer.
set -euo pipefail
run=experiments/jt/cost/time.sh
bash "$run" "$1" 1 balance sparse
bash "$run" "$1" 2 sparse balance
bash "$run" "$1" 3 sparse balance
bash "$run" "$1" 4 balance sparse
