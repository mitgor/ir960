#!/usr/bin/env bash
set -euo pipefail
x=$1
images=(plain o2 o3 cost-auto hybrid-auto new)
if [[ ${2:-} == --experimental-data-placement ]]; then images+=(data); fi
reverse=()
for ((i=${#images[@]}-1; i>=0; --i)); do reverse+=("${images[i]}"); done
bash experiments/jt/cost/time.sh "$x" 1 "${images[@]}"
bash experiments/jt/cost/time.sh "$x" 2 "${reverse[@]}"
