#!/usr/bin/env bash
set -euo pipefail
out=$(cd "${1:?pass the RTEMS gzip build directory}" && pwd)
cd "$(dirname "$0")/../../.."
tc=${I960_TC:-"${I960_WORK:-$HOME/Documents/i960-doom-repro-20261129}/tc"}
port=ports/rtems/gzip
docker run --network none --pull never --rm --platform linux/amd64 \
    -v "$tc:/work/tc:ro" -v "$PWD:/port:ro" -v "$out:/out" -w /out \
    -e PATH=/work/tc/patched3/bin:/usr/local/bin:/usr/bin:/bin \
    i960-repro-toolchain:22.04 sh "/port/$port/cache-link.sh"
PYTHONPATH=. pypy3 "$port/cache.py" "$out"
cmp "$port/cache.json" "$out/cache/results.json"
