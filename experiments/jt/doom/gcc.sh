#!/bin/bash
set -euo pipefail
export PATH=/work/tc/patched3/bin:$PATH
for variant in ${*:-o2 o3 plain}; do
    out=/out/jtbench/$variant
    mkdir -p "$out"/next
    cd "$out"
    flags=(-mrp -mold-align -fno-strict-aliasing)
    case "$variant" in
        o2|o3) flags+=("-O${variant#o}" -funroll-loops) ;;
        plain) flags+=(-O2) ;;
        *) exit 2 ;;
    esac
    for n in doom_column_c doom_span doom_screen_copy FixedMul R_PointOnSide P_AproxDistance boxes doom_nl_memcpy doom_nl_memset; do
        i960-coff-gcc "${flags[@]}" -ffreestanding -fno-builtin -S "/out/$n.c" -o "$n.gcc.s"
    done
    for f in /out/*.gcc.c /out/next/*.gcc.c; do
        name=${f#/out/}
        i960-coff-gcc -std=gnu99 "${flags[@]}" -fcommon -ffreestanding -fno-builtin -S "$f" -o "${name%.c}.s"
    done
done
