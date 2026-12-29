#!/usr/bin/env bash
# Replay the selected placements without re-training on the evaluation scripts.
set -euo pipefail
d=$(cd "$1" && pwd)
x=$(cd "$2" && pwd)
key=$3
dir=experiments/jt/icache
case "$key" in tag|local|fall|live|sparse) ;; *) exit 2 ;; esac
bash experiments/jt/next/build.sh "$d" "$x" "$key"
order=$key
if [[ $key == fall ]]; then order=tag; fi
cp "$dir/$order.rsp" "$x/compact.rsp"
tc=${I960_TC:-${I960_WORK:-$HOME/Documents/i960-doom-repro-20261129}/tc}
docker run --network none --pull never --rm --platform linux/amd64 \
    -v "$tc:/work/tc:ro" -v "$d:/doom:ro" -v "$x:/out" -w /doom/six \
    -e PATH=/work/tc/patched3/bin:/usr/local/bin:/usr/bin:/bin \
    i960-repro-toolchain:22.04 bash -ec '
    i960-elf-ld -r -Map /out/compact-placed.map -o /out/compact.o @/out/compact.rsp
    test -z "$(i960-elf-nm -u /out/compact.o)"'

python3 experiments/jt/next/loops.py "$x/compact.o" "$x/compact-placed.map"
