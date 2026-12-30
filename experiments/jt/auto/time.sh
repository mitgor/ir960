#!/usr/bin/env bash
set -euo pipefail
out=$1
bash experiments/jt/cost/time.sh "$out" 1 hybrid-auto placed cost-auto layout hybrid cost
bash experiments/jt/cost/time.sh "$out" 2 cost hybrid layout cost-auto placed hybrid-auto
