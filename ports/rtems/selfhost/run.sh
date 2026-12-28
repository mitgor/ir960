#!/usr/bin/env bash
set -euo pipefail
out=$(cd "${1:?pass the directory used for ports/rtems/nine/run.sh}" && pwd)
cd "$(dirname "$0")/../../.."
tc=${I960_TC:-"${I960_WORK:-$HOME/Documents/i960-doom-repro-20261129}/tc"}
root=$(cd "${I960_ROOT:-../i960}" && pwd)
export PYTHONPATH=.
port=ports/rtems/selfhost
cmp ports/rtems/nine/results.json "$out/nine/results.json"
mkdir -p "$out/selfhost"
python3 "$port/build.py" "$out/selfhost" "$root/rtems/accele160/app.c"
for v in bootstrap resident; do
    docker run --rm --pull never --network none --platform linux/amd64 \
    --user "$(id -u):$(id -g)" -v "$tc:/work/tc:ro" -v "$root:/i960:ro" -v "$PWD:/port:ro" -v "$out:/out" \
    -w /out/selfhost -e PATH=/work/tc/patched3/bin:/usr/local/bin:/usr/bin:/bin \
    i960-repro-toolchain:22.04 sh "/port/$port/link.sh" "$v"
    python3 "$port/verify.py" "$out/selfhost" "$root/rtems/accele160/emulator" "$v"
    cmp "$port/$v.json" "$out/selfhost/$v.json"
done
