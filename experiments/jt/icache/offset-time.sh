#!/usr/bin/env bash
# Keep each pair adjacent. Reverse the order in the middle two rounds.
set -euo pipefail
export IR960_PROFILE_CPU=1
run=experiments/jt/icache/offset-pair.sh
bash "$run" "$1" 1 offset sparse
bash "$run" "$1" 2 sparse offset
bash "$run" "$1" 3 sparse offset
bash "$run" "$1" 4 offset sparse
