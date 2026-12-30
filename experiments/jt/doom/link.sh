#!/bin/bash
set -euo pipefail
export PATH=/work/tc/patched3/bin:$PATH
cd six
dir=../jtbench
for v in ${*:-o2 o3 plain general jt hybrid}; do
    echo "$v"
    map=gcc30.map
    if [[ $v == hybrid ]]; then map=../swift/swift.map; fi
    objs=(base)
    if [[ $v == o3 ]]; then
        i960-elf-objcopy --globalize-symbol=_fl.10 base "$dir/o3/base"
        objs=("$dir/o3/base")
    fi
    while read -r tag path; do
        [[ $tag == LOAD && $path != base ]] || continue
        file=${path##*/}
        n=${file%%.*}
        case $v in
            o2|o3|plain) asm=$dir/$v/$n.gcc.s ;;
            general|jt) asm=$dir/$v/$n.ir.s ;;
            hybrid)
                case $path in
                    ../swift/R_DrawSpanLow.*|../swift/R_MapPlane.*|../swift/R_DrawColumnLow.*) asm=$dir/$n.late.s ;;
                    *.ir.o|*.ir.obj) objs+=("$dir/jt/$n.ir.o"); continue ;;
                    *) objs+=("$path"); continue ;;
                esac ;;
        esac
        obj=${asm%.s}.o
        i960-elf-as -o "$obj" "$asm"
        if [[ $path == *.gcc.o && ( $v == o* || $v == plain ) ]]; then
            i960-elf-objcopy --wildcard --localize-symbol="*.lf" "$obj"
        fi
        objs+=("$obj")
    done < "$map"
    test "${#objs[@]}" -eq 30
    i960-elf-ld -r -Map "$dir/$v.map" -o "$dir/$v.o" "${objs[@]}"
    i960-elf-nm -u "$dir/$v.o"
    test -z "$(i960-elf-nm -u "$dir/$v.o")"
    i960-elf-ld -Ttext=0x100000 -e _FixedMul -o "$dir/$v.elf" "${objs[@]:1:9}"
    i960-elf-nm -n "$dir/$v.elf" > "$dir/$v.sym"
done
