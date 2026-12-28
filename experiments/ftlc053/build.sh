#!/usr/bin/env bash
# Build candidates without changing either archived experiment.
set -euo pipefail
d=$(cd "$1" && pwd)
r=$(cd "$2" && pwd)
mkdir -p "$3"
out=$(cd "$3" && pwd)
cd "$(dirname "$0")/../.."
export PYTHONPATH=.
tc=${I960_TC:-${I960_WORK:-$HOME/Documents/i960-doom-repro-20261129}/tc}
root=$(cd "${I960_ROOT:-../i960}" && pwd)
mkdir -p "$out"/{timing,engine,source/cross,next/source/cross,jt,ten,nine,gzip}
cp "$d"/jtdata/{ld,nm,o2.o,plain.o,o3.o} "$out/timing/"
cp "$d/jtdata/new.o" "$out/timing/prior.o"
cp "$d/jtdata/hybrid-auto.o" "$out/timing/priorSwift.o"
cp "$d"/*.c "$d"/*.h "$out/engine/"
cp "$d"/*.ftlc.c "$d"/*.gcc.s "$out/"
cp "$d"/next/*.ftlc.c "$out/next/"
cp "$r"/ten/*.c "$out/ten/"
cp build/ir960-front "$out/engine/front"
for x in "$out" "$out/next"; do cp build/ir960-module-front "$x/source/cross/ir960-front"; done
for x in ten gzip; do cp build/ir960-rtems-front "$out/$x/front"; done
python3 ports/rtems/gzip/tune.py "$out/gzip"
docker run --network none --pull never --rm -v "$out:/out" -v "$PWD:/port:ro" -w /out \
    -e FTLC_NOCACHE=1 alpine:3.22 sh -ec '
    (cd engine && sh /port/experiments/engine/frontend.sh)
    sh /port/experiments/ten/frontend.sh
    (cd next && sh /port/experiments/next/frontend.sh)
    export IR960_UNROLL=a
    (cd ten && sh /port/ports/rtems/ten/front.sh)
    (cd gzip && sh /port/ports/rtems/gzip/front.sh --tuned)'
cp "$out"/engine/*.ir "$out/"
python3 - "$out" <<'PY'
from experiments.jt.doom.build import lower_ir
from pathlib import Path
import sys
out = Path(sys.argv[1])
lower_ir(out, out / 'jt', True)
PY
python3 ports/rtems/nine/tune.py "$out/ten" "$out/nine"
python3 ports/rtems/gzip/lower.py "$out/gzip" --tuned --jt-packed
docker run --network none --pull never --rm --platform linux/amd64 \
    -v "$tc:/work/tc:ro" -v "$PWD:/port:ro" -v "$root:/i960:ro" \
    -v "$d:/doom:ro" -v "$r:/rt:ro" -v "$out:/out" -w /out \
    -e PATH=/work/tc/patched3/bin:/usr/local/bin:/usr/bin:/bin \
    i960-repro-toolchain:22.04 bash /port/experiments/ftlc053/link.sh
