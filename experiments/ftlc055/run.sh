#!/usr/bin/env bash
# Run from the repository root with existing offline benchmark inputs.
set -euo pipefail
export IR960_OFFLINE=1 PYTHONPATH=.
: "${I960_ROOT:?Set the local i960 project path}" "${I960_WORK:?Set the offline toolchain workspace}"
d=$(cd "$1" && pwd)
r=$(cd "$2" && pwd)
prev=$(cd "$3" && pwd)
sparse=$4
dir=experiments/ftlc055
mkdir -p build
out=$(mktemp -d "$PWD/build/ftlc055.XXXXXXXX")
echo "Work directory $out"
unset IR960_MODULES IR960_RTEMS
bash tools/build-frontend.sh
IR960_MODULES=1 bash tools/build-frontend.sh
IR960_RTEMS=1 bash tools/build-frontend.sh
bash "$dir/probe.sh" "$out" "$r"
bash experiments/ftlc053/build.sh "$d" "$r" "$out/new"
bash "$dir/render.sh" "$d" "$out" "$sparse"
bash "$dir/time.sh" "$out/timed"
bash "$dir/check.sh" "$d" "$out" "$prev/timed"
bash "$dir/kernel.sh" "$r" "$out" "$prev/rt"
python3 "$dir/record.py" "$d" "$out"
echo "Report $out/results.json"
