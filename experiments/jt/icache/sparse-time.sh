#!/usr/bin/env bash
# Compare the wide-loop trial with dae49b0.
set -euo pipefail
run=experiments/jt/cost/time.sh
bash "$run" "$1" 1 sparse next
bash "$run" "$1" 2 next sparse
bash "$run" "$1" 3 next sparse
bash "$run" "$1" 4 sparse next
