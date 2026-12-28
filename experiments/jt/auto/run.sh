#!/usr/bin/env bash
# Enter with the verified images from the previous cost and placement study.
set -euo pipefail
out=$(cd "${1:?pass the build directory containing jtbench/ and jtcost/}" && pwd)
cd "$(dirname "$0")/../../.."
export I960_WORK=${I960_WORK:-$HOME/Documents/i960-doom-repro-20261129}
export I960_ROOT=$(cd "${I960_ROOT:-../i960}" && pwd)
export PYTHONPATH=.
dir=experiments/jt/auto
work=$out/jtauto
mkdir -p "$work"
cp "$out"/jtcost/{ld,nm,hybrid.o,cost.o,layout.o,placed.o} "$work/"
for v in hybrid cost; do
    pypy3 "$dir/trace.py" "$work" "$v" >"$work/$v.train.log"
done
bash "$dir/plan.sh" "$out"
docker run --network none --pull never --rm --platform linux/amd64 \
    -v "$I960_WORK/tc:/work/tc:ro" -v "$PWD:/port:ro" -v "$out:/out" -w /out \
    i960-repro-toolchain:22.04 bash /port/experiments/jt/auto/link.sh
bash "$dir/time.sh" "$work"
python3 "$dir/record.py" "$work"
