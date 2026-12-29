#!/usr/bin/env bash
# Start from the archived mixed Doom build. No network or card access.
set -euo pipefail
d=$(cd "${1:?archived Doom build}" && pwd)
cd "$(dirname "$0")/../../.."
export PYTHONPATH=. IR960_OFFLINE=1
export I960_WORK=${I960_WORK:-$HOME/Documents/i960-doom-repro-20261129}
export I960_ROOT=$(cd "${I960_ROOT:-../i960}" && pwd)
dir=experiments/jt/icache
mkdir -p build
out=$(mktemp -d "$PWD/build/balance.XXXXXXXX")
echo "Output $out"
mkdir "$out"/{sparse,balance}
cp "$d"/jtdata/{ld,nm} "$out/"
bash "$dir/build.sh" "$d" "$out/sparse" sparse
cp "$out/sparse/compact.o" "$out/sparse.o"
bash "$dir/build.sh" "$d" "$out/balance" balance
cp "$out/balance/compact.o" "$out/flags.o"
pypy3 experiments/jt/data/trace.py "$out" flags >"$out/train.log" 2>&1
padding=$(python3 "$dir/balance_report.py" plan "$out")
bash "$dir/build.sh" "$d" "$out/balance" balance "$padding"
cp "$out/balance/compact.o" "$out/balance.o"
bash "$dir/balance-time.sh" "$out"
bash "$dir/check-route.sh" "$out"
bash "$dir/verify.sh" "$d" "$out" balance
python3 "$dir/balance_report.py" report "$out"
