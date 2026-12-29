#!/usr/bin/env bash
set -euo pipefail
r=$(cd "$1" && pwd)
w=$(cd "$2" && pwd)
prev=$(cd "$3" && pwd)
x=experiments/jt/next
emu="$I960_ROOT/rtems/accele160/emulator"
mkdir -p "$w/rt"
bash "$x/kernel.sh" "$w/rt"
bash "$x/link.sh" "$r" "$w/rt" "$w/new"
cmp "$prev/codec/ir.s" "$w/rt/prior-codec.s"
cmp "$prev/next/all_o3.bin" "$w/rt/prior/all_o3.bin"
python3 "$x/measure.py" kernel "$r" "$w/rt" "$emu"
python3 "$x/measure.py" record "$w/rt" "$emu"
pypy3 "$x/measure.py" gzip "$r" "$w/rt" "$prev/codec"
