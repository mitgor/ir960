#!/usr/bin/env bash
# Compare the wide-loop trial with dae49b0.
set -euo pipefail
run=experiments/jt/cost/time.sh
bash "$run" "$1" 1 live next
bash "$run" "$1" 2 next live
bash "$run" "$1" 3 next live
bash "$run" "$1" 4 live next
