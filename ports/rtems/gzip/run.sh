#!/usr/bin/env bash
set -euo pipefail
out=$(cd "${1:?pass the directory used for ports/rtems/selfhost/run.sh}" && pwd)
cd "$(dirname "$0")/../../.."
tc=${I960_TC:-"${I960_WORK:-$HOME/Documents/i960-doom-repro-20261129}/tc"}
root=$(cd "${I960_ROOT:-../i960}" && pwd)
export PYTHONPATH=.
port=ports/rtems/gzip
mode=${2:-}
extra=""
case "$mode" in
    ""|--tuned|--jt|--jt-tuned|--jt-packed|--jt-compact) ;;
    *) echo "usage: $0 OUT [--tuned|--jt|--jt-tuned|--jt-packed|--jt-compact]" >&2; exit 2 ;;
esac
work=gzip
receipt=$port/results.json
if [[ $mode == --jt-compact ]]; then
    work=gzip-compact
    receipt=$port/compact.json
    mode=--tuned
    extra=--jt-compact
elif [[ $mode == --jt-packed ]]; then
    work=gzip-packed
    receipt=$port/packed.json
    mode=--tuned
    extra=--jt-packed
elif [[ $mode == --jt-tuned ]]; then
    work=gzip-fast
    receipt=$port/jt-tuned.json
    mode=--tuned
    extra=--jt
elif [[ $mode == --tuned ]]; then
    work=gzip-opt
    receipt=$port/tuned.json
elif [[ $mode == --jt ]]; then
    work=gzip-cost
    receipt=$port/cost.json
fi
mkdir -p "$out/$work"
if [[ $mode == --tuned ]]; then
    python3 "$port/tune.py" "$out/$work"
fi
cp build/ir960-rtems-front "$out/$work/front"
docker run --rm --pull never --network none --user "$(id -u):$(id -g)" \
    -v "$out/$work:/out" -v "$PWD:/port:ro" -w /out -e FTLC_NOCACHE=1 -e IR960_UNROLL=a \
    alpine:3.22 sh "/port/$port/front.sh" "$mode"
python3 "$port/lower.py" "$out/$work" "$mode" "$extra"
python3 "$port/prepare.py" "$out/$work" "$root/rtems/accele160" "$mode"
docker run --rm --pull never --network none --platform linux/amd64 \
    --user "$(id -u):$(id -g)" -v "$tc:/work/tc:ro" -v "$root:/i960:ro" -v "$PWD:/port:ro" -v "$out:/out" \
    -w "/out/$work" -e PATH=/work/tc/patched3/bin:/usr/local/bin:/usr/bin:/bin \
    i960-repro-toolchain:22.04 sh "/port/$port/link.sh" "$mode"
python3 "$port/record.py" "$out/$work" "$root/rtems/accele160/emulator" "$mode"
cmp "$receipt" "$out/$work/results.json"
if [[ $work != gzip ]]; then
    python3 "$port/boundaries.py" "$out/$work"
fi
