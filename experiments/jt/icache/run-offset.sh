#!/usr/bin/env bash
# Only move static data. Both builds use the same wide loops and object order.
set -euo pipefail
d=$(cd "${1:?archived Doom build}" && pwd)
cd "$(dirname "$0")/../../.."
export PYTHONPATH=. IR960_OFFLINE=1
export I960_WORK=${I960_WORK:-$HOME/Documents/i960-doom-repro-20261129}
export I960_ROOT=$(cd "${I960_ROOT:-../i960}" && pwd)
dir=experiments/jt/icache
mkdir -p build
out=$(mktemp -d "$PWD/build/offset.XXXXXXXX")
echo "Output $out"
mkdir "$out"/{sparse,offset}
cp "$d"/jtdata/{ld,nm} "$out/"
bash "$dir/build.sh" "$d" "$out/sparse" sparse
cp "$out/sparse/compact.o" "$out/sparse.o"
pypy3 experiments/jt/data/trace.py "$out" sparse >"$out/train.log" 2>&1
padding=$(python3 "$dir/offset_report.py" plan "$out")
bash "$dir/build.sh" "$d" "$out/offset" sparse "$padding"
cp "$out/offset/compact.o" "$out/offset.o"
bash "$dir/offset-time.sh" "$out"
bash "$dir/verify.sh" "$d" "$out" offset
python3 "$dir/offset_report.py" report "$out"
