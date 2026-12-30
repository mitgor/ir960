#!/usr/bin/env bash
# Keep each PyPy invocation isolated and alternate the order of the controls.
set -euo pipefail
run=experiments/jt/cost/time.sh
bash "$run" "$1" 1 next tag local o3
bash "$run" "$1" 2 o3 local tag next
bash "$run" "$1" 3 local next o3 tag
