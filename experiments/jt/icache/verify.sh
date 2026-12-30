#!/usr/bin/env bash
set -euo pipefail
d=$(cd "$1" && pwd)
out=$(cd "$2" && pwd)
shift 2
for key in "$@"; do
    # In the previous test harness the two slots are named compact and next.
    ref=next
    if [[ $key == balance || $key == offset ]]; then ref=sparse; fi
    x="$out/test-$key"
    mkdir -p "$x"
    cp "$out"/{ld,nm} "$x/"
    for ext in elf elf.map; do
        cp "$out/$ref.640.1.json.$ext" "$x/compact.640.1.json.$ext"
        cp "$out/$key.640.1.json.$ext" "$x/next.640.1.json.$ext"
    done
    bash experiments/jt/next/verify.sh "$d" "$x"
    case "$key" in
        balance) pypy3 experiments/jt/icache/probes.py "$x" --sparse --balance ;;
        live|sparse|offset) pypy3 experiments/jt/icache/probes.py "$x" --sparse ;;
        *) pypy3 experiments/jt/icache/probes.py "$x" ;;
    esac
done
