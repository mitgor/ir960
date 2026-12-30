#!/usr/bin/env bash
# Separate, balanced comparison of the fall-through build with dae49b0.
set -euo pipefail
run=experiments/jt/cost/time.sh
bash "$run" "$1" 1 fall next
bash "$run" "$1" 2 next fall
bash "$run" "$1" 3 next fall
bash "$run" "$1" 4 fall next
