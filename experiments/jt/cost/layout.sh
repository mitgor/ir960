#!/usr/bin/env bash
# The new fill expands by six lines. Move the seven-line box helpers
# behind the renderer, restoring one line here and one after wall range.
set -euo pipefail
export PATH=/work/tc/patched3/bin:$PATH
cd six
dir=../jtcost
objs=()
while read -r tag path; do
    [[ $tag == LOAD ]] || continue
    case "$path" in
        */boxes.ir.o) boxes=$path; continue ;;
        */R_StoreWallRange.ir.o|*/doom_nl_memset.ir.o)
            file=${path##*/}
            { cat "${path%.o}.s"; printf "\n.text\n.align 4\n.space 16\n"; } |
                i960-elf-as -o "$dir/$file"
            path="$dir/$file"
            ;;
    esac
    objs+=("$path")
done < "$dir/cost.map"
objs+=("$boxes")
test "${#objs[@]}" -eq 30
i960-elf-ld -r -Map "$dir/layout.map" -o "$dir/layout.o" "${objs[@]}"
test -z "$(i960-elf-nm -u "$dir/layout.o")"
