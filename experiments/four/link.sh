#!/bin/bash
set -euo pipefail
export PATH=/work/tc/patched3/bin:$PATH
opt=()
fourcc=()
while read -r n; do
    if grep -Fqx "$n" four-targets; then
        i960-elf-as -o "$n.four.obj" "$n.four.s"
        opt+=("$n.four.obj")
        fourcc+=("$n.gcc.obj")
    else
        opt+=("$n.ir.obj")
        fourcc+=("$n.ir.obj")
    fi
done < next-targets
link() {
    local name=$1
    shift
    i960-elf-ld -r -Map "$name.map" -o "$name.o" final.next "$@"
    test -z "$(i960-elf-nm -u "$name.o")"
    i960-elf-objdump -dr "$name.o" > "$name.dump"
}
link opt "${opt[@]}"
link fourcc "${fourcc[@]}"
