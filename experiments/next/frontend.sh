#!/bin/sh
set -eu
for u in r_segs r_things p_mobj r_plane w_wad z_zone r_main r_data tables p_tick;do
 ./source/cross/ir960-front -S --emit-ir -w -O2 "$u.ftlc.c" > "$u.ir"
done
