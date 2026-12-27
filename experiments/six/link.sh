#!/bin/bash
set -euo pipefail
export PATH=/work/tc/patched3/bin:$PATH
cd six
weak=()
while read -r n; do weak+=("--weaken-symbol=_$n"); done < <(cat ../targets ../next/next-targets)
sort -u ../needed ../next/next-needed > globals
i960-elf-objcopy --globalize-symbols=globals --add-symbol _ir_am_plr=.bss:0xe4,global \
    "${weak[@]}" named base
for src in *.six.s; do i960-elf-as -o "${src%.s}.o" "$src"; done
for v in candidate sixcc previous gcc30; do
    first=()
    rest=()
    for n in doom_column_c doom_span doom_screen_copy FixedMul R_PointOnSide P_AproxDistance boxes doom_nl_memcpy doom_nl_memset; do
        obj="../$n.ir.o"
        if [[ $v == gcc30 ]]; then obj="../$n.gcc.o"
        elif [[ -f $n.six.o ]]; then
            if [[ $v == candidate ]]; then obj="$n.six.o"; fi
            if [[ $v == sixcc ]]; then obj="../$n.gcc.o"; fi
        fi
        first+=("$obj")
    done
    while read -r n; do
        obj="../$n.ir.obj"
        if [[ $v == gcc30 ]]; then obj="../$n.gcc.obj"
        elif [[ $n == R_RenderSegLoop ]]; then
            if [[ $v == candidate ]]; then obj="$n.six.o"; fi
            if [[ $v == sixcc ]]; then obj="../$n.gcc.obj"; fi
        fi
        rest+=("$obj")
    done < ../targets
    while read -r n; do
        obj="../next/$n.ir.obj"
        if [[ $v == gcc30 ]]; then obj="../next/$n.gcc.obj"
        elif grep -Fqx "$n" ../next/four-targets; then obj="../next/$n.four.obj"; fi
        rest+=("$obj")
    done < ../next/next-targets
    i960-elf-ld -r -Map "$v.map" -o "$v.o" base "${first[@]}" "${rest[@]}"
    test -z "$(i960-elf-nm -u "$v.o")"
    i960-elf-ld -Ttext=0x100000 -e _FixedMul -o "$v.elf" "${first[@]}"
    i960-elf-nm -n "$v.elf" > "$v.sym"
done
