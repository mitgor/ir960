#!/usr/bin/env bash
# Build the ten substitutions in a fresh subdirectory of a completed RTEMS run.
set -euo pipefail
out=$(cd "${1:?pass the output directory from ports/rtems/run.sh}" && pwd)
cd "$(dirname "$0")/../../.."
root=$(cd "${I960_ROOT:-../i960}" && pwd)
work=${I960_WORK:-"$HOME/Documents/i960-doom-repro-20261129"}
tc=${I960_TC:-"$work/tc"}
export PYTHONPATH=.
port=ports/rtems/ten
[[ -s $out/mixed.a && -x build/ir960-rtems-front ]] || { echo "Missing prior kernel or RTEMS frontend" >&2; exit 1; }
mkdir "$out/ten"
cross=(docker run --rm --pull never --network none --platform linux/amd64
    --user "$(id -u):$(id -g)" -v "$tc:/work/tc:ro" -v "$root:/i960:ro" -v "$PWD:/port:ro" -v "$out:/out"
    -w /out/ten -e PATH=/work/tc/patched3/bin:/usr/local/bin:/usr/bin:/bin
    i960-repro-toolchain:22.04)
"${cross[@]}" sh "/port/$port/pre.sh"
python3 "$port/prepare.py" "$out/ten"
cp build/ir960-rtems-front "$out/ten/front"
docker run --rm --pull never --network none --user "$(id -u):$(id -g)" \
    -v "$out/ten:/out" -v "$PWD:/port:ro" -w /out -e FTLC_NOCACHE=1 -e IR960_UNROLL=a \
    alpine:3.22 sh "/port/$port/front.sh"
python3 "$port/lower.py" "$out/ten"
"${cross[@]}" sh "/port/$port/link.sh"
"${cross[@]}" sh "/port/$port/controls.sh"
python3 "$port/trace.py" "$root/rtems/accele160/emulator" "$out/ten/emu"
python3 "$port/record.py" "$out/ten"
cmp "$port/results.json" "$out/ten/results.json"
