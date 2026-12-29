#!/usr/bin/env bash
set -euo pipefail
d=$(cd "$1" && pwd)
x=$(cd "$2" && pwd)
tc=${I960_TC:-${I960_WORK:-$HOME/Documents/i960-doom-repro-20261129}/tc}
dir=experiments/jt/sprint
python3 "$dir/lower.py" "$d" "$x"
docker run --network none --pull never --rm --platform linux/amd64 \
    -v "$tc:/work/tc:ro" -v "$d:/doom:ro" -v "$x:/out" -w /doom/six \
    -e PATH=/work/tc/patched3/bin:/usr/local/bin:/usr/bin:/bin \
    i960-repro-toolchain:22.04 bash -ec '
    objs=()
    for path in $(cat ../jtauto/hybrid.rsp); do
        name=${path##*/}; name=${name%%.*}
        case $name in
          R_RenderSegLoop|R_DrawColumnLow|R_DrawSpanLow|R_DrawPlanes|R_MapPlane|R_DrawMaskedColumn)
            path=/out/$name.o
            i960-elf-as -o "$path" "/out/$name.s" ;;
        esac
        objs+=("$path")
    done
    test "${#objs[@]}" = 30
    i960-elf-ld -r -Map /out/sprint.map -o /out/sprint.o "${objs[@]}"
    test -z "$(i960-elf-nm -u /out/sprint.o)"
    i960-elf-size /out/sprint.o'
