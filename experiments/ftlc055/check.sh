#!/usr/bin/env bash
set -euo pipefail
d=$(cd "$1" && pwd)
w=$(cd "$2" && pwd)
prev=$(cd "$3" && pwd)
mkdir -p "$w/gcc-doom" "$w/verify"
cross() {
    docker run --rm --pull never --network none --platform linux/amd64 \
    -v "$I960_WORK/tc:/work/tc:ro" -v "$d:/out:ro" -v "$w/gcc-doom:/out/jtbench" \
    -v "$PWD:/port:ro" -w /out i960-repro-toolchain:22.04 bash "/port/experiments/jt/doom/$1.sh" o3
}
cross gcc
python3 -c 'from experiments.jt.doom.build import split_gcc, Path
import sys
split_gcc(Path(sys.argv[1]), ("o3",))' "$w/gcc-doom"
cross link
cmp "$w/gcc-doom/o3.o" "$w/timed/o3.o"
cp "$w/timed"/{ld,nm} "$w/verify/"
for ext in elf elf.map; do
    cp "$prev/next.640.1.json.$ext" "$w/verify/compact.640.1.json.$ext"
    cp "$w/timed/port.640.1.json.$ext" "$w/verify/next.640.1.json.$ext"
done
bash experiments/jt/next/verify.sh "$d" "$w/verify"
pypy3 experiments/jt/icache/probes.py "$w/verify" --sparse
