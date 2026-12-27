#!/bin/bash
set -euo pipefail
export PATH=/work/tc/patched3/bin:$PATH
cd six
for asm in ../cross/*.cross.s; do i960-elf-as -o "${asm%.s}.o" "$asm"; done
# Reuse the previous link order. Only replace definitions with an
# explicitly emitted object, leaving every other substitution intact.
objects=()
first=()
while read -r tag path; do
    [[ $tag == LOAD ]] || continue
    name=${path##*/}
    name=${name%%.*}
    if [[ -f ../cross/$name.cross.o ]]; then path="../cross/$name.cross.o"; fi
    objects+=("$path")
    if (( ${#objects[@]} > 1 && ${#objects[@]} <= 10 )); then first+=("$path"); fi
done < candidate.map
test "${#objects[@]}" -eq 30
test "${objects[0]}" = base
i960-elf-ld -r -Map ../cross/cross.map -o ../cross/cross.o "${objects[@]}"
test -z "$(i960-elf-nm -u ../cross/cross.o)"
i960-elf-ld -Ttext=0x100000 -e _FixedMul -o ../cross/cross.elf "${first[@]}"
i960-elf-nm -n ../cross/cross.elf > ../cross/cross.sym
