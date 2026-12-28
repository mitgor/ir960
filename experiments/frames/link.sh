#!/usr/bin/env bash
# Keep the previous engine's object order and kernel subset.
set -euo pipefail
export PATH=/work/tc/patched3/bin:$PATH
cd six
variant=${1:-frames}
suffix=frame
expected=5
if [[ $variant == loops ]]; then
    suffix=loops
    expected=4
fi
for asm in ../frames/*."$suffix".s; do i960-elf-as -o "${asm%.s}.o" "$asm"; done
objects=()
changed=0
while read -r tag path; do
    [[ $tag == LOAD ]] || continue
    name=${path##*/}
    obj=../frames/${name%%.*}.$suffix.o
    if [[ -f $obj ]]; then
        path=$obj
        changed=$((changed+1))
    fi
    objects+=("$path")
done < ../views/views.map
test "${#objects[@]}" -eq 30
test "${objects[0]}" = base
test "$changed" -eq "$expected"
i960-elf-ld -r -Map ../frames/"$variant".map -o ../frames/"$variant".o "${objects[@]}"
test -z "$(i960-elf-nm -u ../frames/"$variant".o)"
i960-elf-ld -Ttext=0x100000 -e _FixedMul -o ../frames/"$variant".elf "${objects[@]:1:9}"
i960-elf-nm -n ../frames/"$variant".elf > ../frames/"$variant".sym
