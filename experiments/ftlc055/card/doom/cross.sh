#!/usr/bin/env bash
set -euo pipefail
out=$(cd "$1" && pwd)
src=$(cd "$(dirname "$0")" && pwd)
shift
docker run --network none --pull never --rm --platform linux/amd64 \
    -v "$I960_WORK/tc:/work/tc:ro" -v "$src:/src:ro" -v "$out:/out" -w /out \
    -e PATH=/work/tc/patched3/bin:/usr/local/bin:/usr/bin:/bin \
    i960-repro-toolchain:22.04 "$@"
