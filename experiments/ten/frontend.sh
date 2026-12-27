#!/bin/sh
set -eu
for u in am_map r_draw r_plane r_things r_segs v_video;do
 ./source/cross/ir960-front -S --emit-ir -w -O2 "$u.ftlc.c" > "$u.ir"
done
