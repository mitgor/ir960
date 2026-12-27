#!/bin/bash
set -euo pipefail
export PATH=/work/tc/patched3/bin:$PATH
for u in r_segs r_things p_mobj r_plane w_wad z_zone r_main r_data tables p_tick;do
 i960-coff-gcc -std=gnu99 -mrp -mold-align -O2 -funroll-loops -fno-strict-aliasing -fcommon -ffreestanding -fno-builtin -S "$u.gcc.c" -o "$u.gcc.s"
done
