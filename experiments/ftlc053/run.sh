#!/usr/bin/env bash
# Inputs are the completed JT data and RTEMS packed-gzip studies from 166ec84.
set -euo pipefail
d=$(cd "${1:?pass the archived Doom directory}" && pwd)
r=$(cd "${2:?pass the archived RTEMS directory}" && pwd)
cd "$(dirname "$0")/../.."
export I960_WORK=${I960_WORK:-$HOME/Documents/i960-doom-repro-20261129}
export I960_ROOT=$(cd "${I960_ROOT:-../i960}" && pwd)
export PYTHONPATH=.
dir=experiments/ftlc053
out=$(mktemp -d "$PWD/build/ftlc053.XXXXXXXX")
echo "Build directory $out"
bash "$dir/build.sh" "$d" "$r" "$out"
mkdir "$out/probe"
bash "$dir/probe.sh" "$out/probe"
python3 "$dir/rtems.py" "$r" "$out" "$I960_ROOT/rtems/accele160/emulator"
pypy3 "$dir/codec.py" "$r" "$out"
bash experiments/jt/cost/time.sh "$out/timing" 1 plain o2 o3 prior priorSwift port portSwift
bash experiments/jt/cost/time.sh "$out/timing" 2 portSwift port priorSwift prior o3 o2 plain
python3 "$dir/record.py" "$out"
