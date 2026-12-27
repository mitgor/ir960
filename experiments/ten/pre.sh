#!/bin/bash
set -euo pipefail
export PATH=/work/tc/patched3/bin:$PATH
d=/work/var/v20-patched3-mac/eng/doomgeneric-e257a09527062bfb986b6e5e0780839b6cbd5b71/doomgeneric
for u in am_map r_draw r_plane r_things r_segs v_video;do
 i960-coff-gcc -std=gnu99 -O2 -funroll-loops -fno-strict-aliasing -fcommon -DCMAP256 -DDOOMGENERIC_RESX=320 -DDOOMGENERIC_RESY=200 -I"$d" -DDOOM_WAD_PROFILE -DDOOM_VISIBLE -DDOOM_FAST_FIXED_DIV -mrp -ffreestanding -fno-builtin -I/work/tree/game/doom/include -I/work/src/newlib-1.11.0/newlib/libc/include -DDOOM_WAD_CACHE -I/work/tree/game/doom/runtime/cache -DDOOM_STARTUP -mold-align -E -P "$d/$u.c" > "$u.c"
done
