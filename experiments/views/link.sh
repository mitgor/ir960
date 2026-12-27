#!/usr/bin/env bash
# Keep the previous engine's object order and kernel subset.
set -euo pipefail
export PATH=/work/tc/patched3/bin:$PATH
cd six
for asm in ../views/*.view.s; do i960-elf-as -o "${asm%.s}.o" "$asm"; done
objects=()
changed=0
while read -r tag path; do
    [[ $tag == LOAD ]] || continue
    name=${path##*/}
    obj=../views/${name%%.*}.view.o
    if [[ -f $obj ]]; then
        path=$obj
        changed=$((changed+1))
    fi
    objects+=("$path")
done < ../pairs/pairs.map
test "${#objects[@]}" -eq 30
test "${objects[0]}" = base
test "$changed" -eq 7
i960-elf-ld -r -Map ../views/views.map -o ../views/views.o "${objects[@]}"
test -z "$(i960-elf-nm -u ../views/views.o)"
i960-elf-ld -Ttext=0x100000 -e _FixedMul -o ../views/views.elf "${objects[@]:1:9}"
i960-elf-nm -n ../views/views.elf > ../views/views.sym
