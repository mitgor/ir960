#!/usr/bin/env bash
set -euo pipefail
out=$(cd "$1" && pwd)
docker run --network none --pull never --rm --platform linux/amd64 \
  -v "$I960_ROOT:/i960:ro" -v "$I960_WORK/tc:/work/tc:ro" -v "$out:/out" -w /out \
  -e PATH=/work/tc/patched3/bin:/usr/local/bin:/usr/bin:/bin \
  i960-repro-toolchain:22.04 bash -ec '
  mkdir -p gcc
  ln -sfn /i960/artifacts/rtems-20261011/sources gcc/sources
  ACCELE_EXP_CFLAGS="-O3 -funroll-loops" python3 -B /i960/rtems/build.py --profile accele160 \
     --work /out/gcc --cross /work/tc/patched3/bin/i960-coff- >gcc.log 2>&1 || { tail -30 gcc.log; exit 1; }
  unlink gcc/sources
  cd gcc
  cp accele160/kernel.map all_o3.map
  cp accele160/kernel.bin all_o3.bin
  cp accele160/kernel.symbols all_o3.sym'
