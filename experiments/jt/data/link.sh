#!/usr/bin/env bash
set -euo pipefail
export PATH=/work/tc/patched3/bin:$PATH
cd six
x=../jtdata
case "$1" in
    train)
        for n in doom_screen_copy doom_column_c; do
            i960-elf-as -o "$x/$n.ir.o" "$x/$n.ir.s"
        done
        sed -E 's#^../jtcost/jt/(doom_screen_copy|doom_column_c)\.ir\.o$#../jtdata/\1.ir.o#' ../jtauto/cost.rsp > "$x/train.rsp"
        objs=()
        while read -r tag path; do
            [[ $tag == LOAD && $path != base ]] || continue
            case "$path" in
                */doom_screen_copy.ir.o|*/doom_column_c.ir.o) path="$x/${path##*/}" ;;
            esac
            objs+=("$path")
        done < ../jtcost/cost.map
        i960-elf-ld -Ttext=0x100000 -e _FixedMul -o "$x/new.elf" "${objs[@]:0:9}"
        i960-elf-nm -n "$x/new.elf" > "$x/new.sym"
        i960-elf-ld -r -Map "$x/train.map" -o "$x/train.o" "@$x/train.rsp"
        ;;
    new)
        i960-elf-ld -r -Map "$x/new.map" -o "$x/new.o" "@$x/new.rsp"
        test -z "$(i960-elf-nm -u "$x/new.o")"
        ;;
    data)
        i960-elf-as -o "$x/banks.o" "$x/banks.s"
        i960-elf-ld -r -Map "$x/data.map" -o "$x/data.o" "$x/hybrid-auto.o" "$x/banks.o"
        test -z "$(i960-elf-nm -u "$x/data.o")"
        ;;
    *) exit 2 ;;
esac
