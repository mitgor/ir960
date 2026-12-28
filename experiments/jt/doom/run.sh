#!/usr/bin/env bash
# Requires the complete output directory from ./run.sh --swift.
set -euo pipefail
out=$(cd "${1:?pass the build directory containing swift/}" && pwd)
cd "$(dirname "$0")/../../.."
export I960_WORK=${I960_WORK:-$HOME/Documents/i960-doom-repro-20261129}
export I960_ROOT=$(cd "${I960_ROOT:-../i960}" && pwd)
export PYTHONPATH=.
dir=experiments/jt/doom
work=$out/jtbench
mkdir -p "$work"
cp "$out"/swift/{ld,nm,swift.o} "$work/"
cross() {
    docker run --rm --pull never --platform linux/amd64 --network none \
        -v "$I960_WORK/tc:/work/tc:ro" -v "$PWD:/port:ro" -v "$out:/out" -w /out \
        i960-repro-toolchain:22.04 bash "/port/$dir/$1.sh"
}
cross gcc
python3 "$dir/build.py" "$out"
cross link
cmp "$work/o2.o" "$out/swift/gcc30.o"
pypy3 experiments/engine/check.py "$work" o2 o3 plain general jt hybrid
bash "$dir/time.sh" "$work"
bash "$dir/time.sh" "$work" plain
python3 "$dir/record.py" "$work"
