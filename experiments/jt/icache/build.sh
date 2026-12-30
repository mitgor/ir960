#!/usr/bin/env bash
# Replay the selected placements without re-training on the evaluation scripts.
set -euo pipefail
d=$(cd "$1" && pwd)
x=$(cd "$2" && pwd)
key=$3
pad=${4:-0}
if ! [[ $pad =~ ^(0|[1-9][0-9]{0,3})$ ]] || (( pad > 4080 || pad % 16 )); then
    echo "Expected a 16-byte multiple from 0 to 4080" >&2
    exit 2
fi
dir=experiments/jt/icache
case "$key" in tag|local|fall|live|sparse|balance) ;; *) exit 2 ;; esac
bash experiments/jt/next/build.sh "$d" "$x" "$key"
order=$key
if [[ $key == fall ]]; then order=tag; fi
cp "$dir/$order.rsp" "$x/compact.rsp"
tc=${I960_TC:-${I960_WORK:-$HOME/Documents/i960-doom-repro-20261129}/tc}
docker run --network none --pull never --rm --platform linux/amd64 \
    -v "$tc:/work/tc:ro" -v "$d:/doom:ro" -v "$x:/out" -w /doom/six \
    -e PAD="$pad" -e PATH=/work/tc/patched3/bin:/usr/local/bin:/usr/bin:/bin \
    i960-repro-toolchain:22.04 bash -ec '
    extra=()
    if [ "$PAD" != 0 ]; then
        printf ".text\n.align 4\n.space %s\n" "$PAD" > /out/align.s
        i960-elf-as -o /out/align.o /out/align.s
        extra=(/out/align.o)
    fi
    i960-elf-ld -r -Map /out/compact-placed.map -o /out/compact.o @/out/compact.rsp "${extra[@]}"
    test -z "$(i960-elf-nm -u /out/compact.o)"'

python3 experiments/jt/next/loops.py "$x/compact.o" "$x/compact-placed.map"
