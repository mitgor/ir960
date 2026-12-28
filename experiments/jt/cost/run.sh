#!/usr/bin/env bash
# Use a retained --swift tree with the previous JT controls, or rebuild
# those controls at the previous commit as described in results/jt-cost.md.
set -euo pipefail
out=$(cd "${1:?pass the build directory containing swift/ and jtbench/}" && pwd)
cd "$(dirname "$0")/../../.."
export I960_WORK=${I960_WORK:-$HOME/Documents/i960-doom-repro-20261129}
export I960_ROOT=$(cd "${I960_ROOT:-../i960}" && pwd)
export PYTHONPATH=.
dir=experiments/jt/cost
work=$out/jtcost
mkdir -p "$work"
cp "$out"/jtbench/{ld,nm,plain.o,o2.o,o3.o,jt.o,hybrid.o} "$work/"
cp -R "$out"/jtbench/{plain,o2,o3} "$work/"
python3 -c 'from experiments.jt.doom.build import build, Path, sys; build(Path(sys.argv[1]), "jtcost")' "$out"
docker run --network none --pull never --rm --platform linux/amd64 \
    -v "$I960_WORK/tc:/work/tc:ro" -v "$PWD:/port:ro" -v "$out:/out" -w /out \
    i960-repro-toolchain:22.04 bash -ec 'bash /port/experiments/jt/cost/link.sh; bash /port/experiments/jt/cost/layout.sh'
pypy3 experiments/engine/check.py "$work" cost placed
bash "$dir/time.sh" "$work" 1 plain o2 o3 jt hybrid cost placed
bash "$dir/time.sh" "$work" 2 placed cost hybrid jt o3 o2 plain
for trial in 1 2; do bash "$dir/time.sh" "$work" "$trial" layout; done
python3 "$dir/record.py" "$work"
