#!/usr/bin/env bash
set -euo pipefail
run=experiments/jt/cost/time.sh
bash "$run" "$1" 1 compact next full o3
bash "$run" "$1" 2 o3 full next compact
bash "$run" "$1" 3 next compact o3 full
