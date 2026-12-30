#!/usr/bin/env bash
set -euo pipefail
d=$(cd "$1" && pwd)
w=$(cd "$2" && pwd)
mkdir -p "$w"/{timed,render}
cp "$d"/jtdata/{ld,nm,o3.o} "$w/timed/"
cp "$3" "$w/timed/sparse.o"
dir=experiments/jt/icache
bash "$dir/build.sh" "$d" "$w/render" sparse
docker run --rm --network none --pull never --platform linux/amd64 \
    -v "$I960_WORK/tc:/work/tc:ro" -v "$d:/doom:ro" -v "$w/new/jt:/doom/jtbench/jt:ro" -v "$w/render:/out" -w /doom/six \
    -e PATH=/work/tc/patched3/bin:/usr/local/bin:/usr/bin:/bin \
    i960-repro-toolchain:22.04 bash -ec '
    i960-elf-ld -r -Map /out/compact-placed.map -o /out/compact.o @/out/compact.rsp
    test -z "$(i960-elf-nm -u /out/compact.o)"'
python3 experiments/jt/next/loops.py "$w/render/compact.o" "$w/render/compact-placed.map"
cp "$w/render/compact.o" "$w/timed/port.o"
shasum -a 256 "$w/timed"/*.o
