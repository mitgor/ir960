#!/usr/bin/env bash
set -euo pipefail
x=$1
bash experiments/jt/cost/time.sh "$x" 1 plain o2 o3 cost-auto hybrid-auto new data
bash experiments/jt/cost/time.sh "$x" 2 data new hybrid-auto cost-auto o3 o2 plain
