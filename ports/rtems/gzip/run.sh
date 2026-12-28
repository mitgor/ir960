#!/usr/bin/env bash
set -euo pipefail
out=$(cd "${1:?pass the directory used for ports/rtems/selfhost/run.sh}" && pwd)
cd "$(dirname "$0")/../../.."
tc=${I960_TC:-"${I960_WORK:-$HOME/Documents/i960-doom-repro-20261129}/tc"}
root=$(cd "${I960_ROOT:-../i960}" && pwd)
export PYTHONPATH=.
port=ports/rtems/gzip
mkdir -p "$out/gzip"
cp build/ir960-rtems-front "$out/gzip/front"
docker run --rm --pull never --network none --user "$(id -u):$(id -g)" \
    -v "$out/gzip:/out" -v "$PWD:/port:ro" -w /out -e FTLC_NOCACHE=1 -e IR960_UNROLL=a \
    alpine:3.22 sh "/port/$port/front.sh"
python3 "$port/lower.py" "$out/gzip"
python3 "$port/prepare.py" "$out/gzip" "$root/rtems/accele160"
docker run --rm --pull never --network none --platform linux/amd64 \
    --user "$(id -u):$(id -g)" -v "$tc:/work/tc:ro" -v "$root:/i960:ro" -v "$PWD:/port:ro" -v "$out:/out" \
    -w /out/gzip -e PATH=/work/tc/patched3/bin:/usr/local/bin:/usr/bin:/bin \
    i960-repro-toolchain:22.04 sh "/port/$port/link.sh"
python3 "$port/record.py" "$out/gzip" "$root/rtems/accele160/emulator"
cmp "$port/results.json" "$out/gzip/results.json"
