#!/usr/bin/env bash
# Start from the retained jt-auto build. Keep its controls immutable.
set -euo pipefail
out=$(cd "${1:?pass the build directory containing jtauto/ and jtcost/}" && pwd)
shift
if (( $# > 1 )) || [[ $# == 1 && $1 != --experimental-data-placement ]]; then
    echo "Usage: $0 DOOM_BUILD [--experimental-data-placement]" >&2
    exit 2
fi
cd "$(dirname "$0")/../../.."
export I960_WORK=${I960_WORK:-$HOME/Documents/i960-doom-repro-20261129}
export I960_ROOT=$(cd "${I960_ROOT:-../i960}" && pwd)
export PYTHONPATH=.
dir=experiments/jt/data
x=$out/jtdata
mkdir -p "$x"
cp "$out"/jtauto/{ld,nm,cost-auto.o,hybrid-auto.o} "$x/"
cp "$out"/jtcost/{plain,o2,o3}.o "$x/"
profiles=(cost-auto)
if (( $# )); then profiles+=(hybrid-auto); fi
for v in "${profiles[@]}"; do
    pypy3 "$dir/trace.py" "$x" "$v" >"$x/$v.trace.log"
    "$x/nm" -n "$x/$v.640.train.json.elf" >"$x/$v.sym"
done
link_image() {
    docker run --network none --pull never --rm --platform linux/amd64 \
        -v "$I960_WORK/tc:/work/tc:ro" -v "$PWD:/port:ro" -v "$out:/out" -w /out \
        i960-repro-toolchain:22.04 bash "/port/$dir/link.sh" "$1"
}
bash "$dir/build.sh" "$out"
link_image train
pypy3 experiments/engine/check.py "$x" new
pypy3 experiments/jt/auto/trace.py "$x" train >"$x/train.log"
python3 tools/cache_order.py "$x/train.map" "$x/train.lines" "$x/new.rsp" --cwd "$out/six" >"$x/new.plan.json"
link_image new
if (( $# )); then
    python3 "$dir/banks.py" "$x"
    link_image data
fi
bash "$dir/time.sh" "$x" "$@"
python3 "$dir/record.py" "$x" "$@"
