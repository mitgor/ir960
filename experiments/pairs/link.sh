#!/bin/bash
set -euo pipefail
export PATH=/work/tc/patched3/bin:$PATH
cd six
for asm in ../pairs/*.pair.s; do i960-elf-as -o "${asm%.s}.o" "$asm"; done
for v in compiler pairs; do
    objects=()
    first=()
    while read -r tag path; do
        [[ $tag == LOAD ]] || continue
        name=${path##*/}
        name=${name%%.*}
        if [[ -f ../pairs/$name.pair.o && ( $name != AM_* || $v == pairs ) ]]; then
            path="../pairs/$name.pair.o"
        fi
        objects+=("$path")
        if (( ${#objects[@]} > 1 && ${#objects[@]} <= 10 )); then first+=("$path"); fi
    done < ../cross/cross.map
    test "${#objects[@]}" -eq 30
    test "${objects[0]}" = base
    i960-elf-ld -r -Map "../pairs/$v.map" -o "../pairs/$v.o" "${objects[@]}"
    test -z "$(i960-elf-nm -u "../pairs/$v.o")"
    i960-elf-ld -Ttext=0x100000 -e _FixedMul -o "../pairs/$v.elf" "${first[@]}"
    i960-elf-nm -n "../pairs/$v.elf" > "../pairs/$v.sym"
done
