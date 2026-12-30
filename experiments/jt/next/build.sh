#!/usr/bin/env bash
set -euo pipefail
d=$(cd "$1" && pwd)
x=$(cd "$2" && pwd)
tc=${I960_TC:-${I960_WORK:-$HOME/Documents/i960-doom-repro-20261129}/tc}
dir=experiments/jt/next
case "${3:-next}" in
    balance) python3 experiments/jt/icache/balance.py "$d" "$x" ;;
    live|sparse) python3 experiments/jt/icache/live.py "$d" "$x" "$3" ;;
    tag|local|fall) python3 experiments/jt/icache/lower.py "$d" "$x" "$3" ;;
    *) python3 "$dir/doom.py" "$d" "$x" "${3:-next}" ;;
esac
docker run --network none --pull never --rm --platform linux/amd64 \
    -v "$tc:/work/tc:ro" -v "$d:/doom:ro" -v "$x:/out" -w /doom/six \
    -e PATH=/work/tc/patched3/bin:/usr/local/bin:/usr/bin:/bin \
    i960-repro-toolchain:22.04 bash -ec '
    objs=()
    i960-elf-objcopy -W _R_DrawVisSprite -W _R_ScaleFromGlobalAngle -W _R_RenderMaskedSegRange -W _R_PointToDist -W _R_FindPlane -W _R_CheckPlane base /out/core.o
    for path in $(cat ../jtauto/hybrid.rsp); do
        name=${path##*/}; name=${name%%.*}
        case $name in
          base) path=/out/core.o ;;
          R_StoreWallRange|R_RenderSegLoop|R_DrawColumnLow|R_DrawSpanLow|R_DrawPlanes|R_MapPlane|R_DrawMaskedColumn)
            path=/out/$name.o
            i960-elf-as -o "$path" "/out/$name.s" ;;
        esac
        objs+=("$path")
    done
    test "${#objs[@]}" = 30
    i960-elf-ld -r -Map /out/compact.map -o /out/compact.o "${objs[@]}"
    test -z "$(i960-elf-nm -u /out/compact.o)"
    i960-elf-size /out/compact.o'

python3 experiments/jt/next/loops.py "$x/compact.o" "$x/compact.map"
