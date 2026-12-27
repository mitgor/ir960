#!/bin/bash
set -euo pipefail
export PATH=/work/tc/patched3/bin:$PATH
i960-elf-objcopy --globalize-symbol=_doom_span --globalize-symbol=_doom_screen_copy named.o global.o
i960-elf-objdump -r global.o > global.rel
test "$(grep -c ' _doom_span$' global.rel)" = 2
test "$(grep -c ' _doom_screen_copy$' global.rel)" = 1
link() {
    local variant=$1 compiler=$2
    shift 2
    local objs=() weak=()
    for unit in "$@"; do
        case "$unit/$variant" in
            doom_column_c/column|doom_column_c/engine2) objs+=(column2.obj) ;;
            doom_column_c/engine4) objs+=(column4.obj) ;;
            *) objs+=("$unit.$compiler.o") ;;
        esac
        if [[ $unit = boxes ]]; then
            weak+=(--weaken-symbol=_M_ClearBox --weaken-symbol=_M_AddToBox)
        else
            weak+=("--weaken-symbol=_$unit")
        fi
    done
    i960-elf-objcopy "${weak[@]}" global.o "$variant.base"
    i960-elf-ld -r -Map "$variant.map" -o "$variant.o" "$variant.base" "${objs[@]}"
    i960-elf-objdump -dr "$variant.o" > "$variant.dump"
}
engine=(doom_column_c doom_span doom_screen_copy FixedMul R_PointOnSide P_AproxDistance boxes)
runtime=(doom_nl_memcpy doom_nl_memset)
link column ir doom_column_c
link engine2 ir "${engine[@]}"
link engine4 ir "${engine[@]}"
link engine ir "${engine[@]}"
link full ir "${engine[@]}" "${runtime[@]}"
link hot gcc "${engine[@]}" "${runtime[@]}"
link hotengine gcc "${engine[@]}"
