#!/usr/bin/env bash
set -euo pipefail
export PATH=/work/tc/patched3/bin:$PATH
cd six
dir=../jtcost
while read -r tag path; do
    [[ $tag == LOAD && $path != base ]] || continue
    file=${path##*/}
    i960-elf-as -o "$dir/jt/$file" "$dir/jt/${file%.o}.s"
done < ../jtbench/jt.map
for v in cost placed; do
    map=jt
    if [[ $v == placed ]]; then map=hybrid; fi
    objs=(base)
    while read -r tag path; do
        [[ $tag == LOAD && $path != base ]] || continue
        case "$path" in
            ../jtbench/jt/*) path="$dir/jt/${path##*/}" ;;
        esac
        if [[ $v == placed && $path == */boxes.ir.o ]]; then
            # Restore the previous renderer's measured cache set placement.
            { cat "$dir/jt/boxes.ir.s"; printf "\n.text\n.align 4\n.space 32\n"; } |
                i960-elf-as -o "$dir/boxes.ir.o"
            path="$dir/boxes.ir.o"
        fi
        objs+=("$path")
    done < "../jtbench/$map.map"
    test "${#objs[@]}" -eq 30
    i960-elf-ld -r -Map "$dir/$v.map" -o "$dir/$v.o" "${objs[@]}"
    test -z "$(i960-elf-nm -u "$dir/$v.o")"
    i960-elf-ld -Ttext=0x100000 -e _FixedMul -o "$dir/$v.elf" "${objs[@]:1:9}"
    i960-elf-nm -n "$dir/$v.elf" > "$dir/$v.sym"
done
