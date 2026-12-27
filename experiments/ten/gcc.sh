#!/bin/bash
set -euo pipefail
export PATH=/work/tc/patched3/bin:$PATH
for u in am_map r_draw r_plane r_things r_segs v_video;do
 i960-coff-gcc -std=gnu99 -mrp -mold-align -O2 -funroll-loops -fno-strict-aliasing -fcommon -ffreestanding -fno-builtin -S "$u.gcc.c" -o "$u.gcc.s"
done
