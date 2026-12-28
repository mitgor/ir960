#!/usr/bin/env bash
set -euo pipefail
out=$(cd "${1:?pass the same directory as for ports/rtems/ten/run.sh}" && pwd)
cd "$(dirname "$0")/../../.."
root=$(cd "${I960_ROOT:-../i960}" && pwd)
work=${I960_WORK:-"$HOME/Documents/i960-doom-repro-20261129"}
tc=${I960_TC:-"$work/tc"}
export PYTHONPATH=.
port=ports/rtems/native
[[ -s $out/ten/ir.a ]] || { echo "Run the ten-function benchmark first" >&2; exit 1; }
tmp=$(mktemp -d "$out/ten/bootstrap.XXXXXXXX")
trap 'rm -rf "$tmp"' EXIT
IR960_UNROLL=a python3 tools/compile-c.py --save-ir "$tmp/encoder.ir" "$port/encode.c" \
    ir960_reg:iiii ir960_mem:iiii >"$tmp/encoder.s"
mv "$tmp"/encoder.* "$out/ten/"
python3 "$port/bundle.py" "$out/ten" "$root/rtems/accele160/app.c"
docker run --rm --pull never --network none --platform linux/amd64 \
    --user "$(id -u):$(id -g)" -v "$tc:/work/tc:ro" -v "$root:/i960:ro" -v "$PWD:/port:ro" -v "$out:/out" \
    -w /out/ten -e PATH=/work/tc/patched3/bin:/usr/local/bin:/usr/bin:/bin \
    i960-repro-toolchain:22.04 sh "/port/$port/link.sh"
python3 "$port/verify.py" "$out/ten" "$root/rtems/accele160/emulator/build/accele160-emu"
cmp "$port/results.json" "$out/ten/native-results.json"
