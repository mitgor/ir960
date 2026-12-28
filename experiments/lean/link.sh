#!/usr/bin/env bash
# Keep the previous engine's object order and kernel subset.
set -euo pipefail
export PATH=/work/tc/patched3/bin:$PATH
cd six
variant=lean
suffix=lean
expected=5
for asm in ../lean/*."$suffix".s; do i960-elf-as -o "${asm%.s}.o" "$asm"; done
objects=()
changed=0
while read -r tag path; do
    [[ $tag == LOAD ]] || continue
    name=${path##*/}
    obj=../lean/${name%%.*}.$suffix.o
    if [[ -f $obj ]]; then
        path=$obj
        changed=$((changed+1))
    fi
    objects+=("$path")
done < ../fast/fast.map
test "${#objects[@]}" -eq 30
test "${objects[0]}" = base
test "$changed" -eq "$expected"
i960-elf-ld -r -Map ../lean/"$variant".map -o ../lean/"$variant".o "${objects[@]}"
test -z "$(i960-elf-nm -u ../lean/"$variant".o)"
i960-elf-ld -Ttext=0x100000 -e _FixedMul -o ../lean/"$variant".elf "${objects[@]:1:9}"
i960-elf-nm -n ../lean/"$variant".elf > ../lean/"$variant".sym
