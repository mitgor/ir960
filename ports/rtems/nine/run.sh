#!/usr/bin/env bash
set -euo pipefail
out=$(cd "${1:?pass the directory used for ports/rtems/ten/run.sh}" && pwd)
cd "$(dirname "$0")/../../.."
tc=${I960_TC:-"${I960_WORK:-$HOME/Documents/i960-doom-repro-20261129}/tc"}
root=$(cd "${I960_ROOT:-../i960}" && pwd)
export PYTHONPATH=.
port=ports/rtems/nine
cmp ports/rtems/ten/results.json "$out/ten/results.json"
mkdir -p "$out/nine"
python3 "$port/tune.py" "$out/ten" "$out/nine"
docker run --rm --pull never --network none --platform linux/amd64 \
    --user "$(id -u):$(id -g)" -v "$tc:/work/tc:ro" -v "$root:/i960:ro" -v "$PWD:/port:ro" -v "$out:/out" \
    -w /out/nine -e PATH=/work/tc/patched3/bin:/usr/local/bin:/usr/bin:/bin \
    i960-repro-toolchain:22.04 sh "/port/$port/link.sh"
python3 "$port/record.py" "$out/nine"
cmp "$port/results.json" "$out/nine/results.json"
