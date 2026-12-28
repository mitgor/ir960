#!/usr/bin/env bash
# Keep the previous engine's object order and kernel subset.
set -euo pipefail
export PATH=/work/tc/patched3/bin:$PATH
cd six
variant=swift
suffix=swift
expected=10
for asm in ../swift/*."$suffix".s; do i960-elf-as -o "${asm%.s}.o" "$asm"; done
objects=()
changed=0
while read -r tag path; do
    [[ $tag == LOAD ]] || continue
    name=${path##*/}
    obj=../swift/${name%%.*}.$suffix.o
    if [[ -f $obj ]]; then
        path=$obj
        changed=$((changed+1))
    fi
    objects+=("$path")
done < ../slim/slim.map
test "${#objects[@]}" -eq 30
test "${objects[0]}" = base
test "$changed" -eq "$expected"
i960-elf-ld -r -Map ../swift/"$variant".map -o ../swift/"$variant".o "${objects[@]}"
test -z "$(i960-elf-nm -u ../swift/"$variant".o)"
i960-elf-ld -Ttext=0x100000 -e _FixedMul -o ../swift/"$variant".elf "${objects[@]:1:9}"
i960-elf-nm -n ../swift/"$variant".elf > ../swift/"$variant".sym
