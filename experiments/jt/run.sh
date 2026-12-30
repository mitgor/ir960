#!/usr/bin/env bash
# Requires the local FTLC exporter and i960 cross-toolchain, no RTEMS tree.
set -euo pipefail
cd "$(dirname "$0")/../.."
tc=${I960_TC:-"${I960_WORK:-$HOME/Documents/i960-doom-repro-20261129}/tc"}
export PYTHONPATH=. IR960_UNROLL=a
out=$(mktemp -d "$PWD/build/jt.XXXXXXXX")
echo "Build directory $out"
mode=${1:---jt}
case "$mode" in
    --jt|--jt-next) ;;
    *) echo "Expected --jt or --jt-next" >&2; exit 2 ;;
esac
exports=(frame_fnv:pi stage_frame:ppi column:pppiii ready_index:i ring_space:iii copy_page:pp checked_page:ppi)
python3 tools/compile-c.py "$mode" --save-ir "$out/input.ir" kernels.c "${exports[@]}" > "$out/ir960.s"
python3 ir960.py "$out/input.ir" "${exports[@]}" > "$out/default.s"
python3 experiments/jt/verify.py "$out" "$mode" --generate
docker run --rm --pull never --platform linux/amd64 --network none \
    --user "$(id -u):$(id -g)" -v "$tc:/work/tc:ro" -v "$PWD:/port:ro" -v "$out:/out" \
    -w /out i960-repro-toolchain:22.04 bash -ec '
    sh /port/assemble.sh
    export PATH=/work/tc/patched3/bin:$PATH
    i960-elf-as -o probes.o probes.s
    i960-elf-ld -Ttext=0x100000 -e _packed -o probes.elf probes.o
    i960-elf-nm -n probes.elf >probes.sym
    '
"${IR960_PYTHON:-python3}" bench.py "$out" > "$out/results.json"
python3 experiments/jt/verify.py "$out" "$mode"
if [[ $mode == --jt ]]; then cmp results/jt-copy.json "$out/results.json"; fi
