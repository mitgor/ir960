#!/bin/bash
set -euo pipefail
export PATH=/work/tc/patched3/bin:$PATH
weak=()
ir=()
gcc=()
while read -r n;do
  weak+=("--weaken-symbol=_$n")
  ir+=("$n.ir.obj")
  gcc+=("$n.gcc.obj")
  for c in ir gcc; do
    i960-elf-as -o "$n.$c.obj" "$n.$c.s"
  done
done < targets
i960-elf-nm -u "${ir[@]}" "${gcc[@]}" | awk '$1=="U"{print $2}'|sort -u >needed
for v in full hot;do
 i960-elf-objcopy --globalize-symbols=needed --add-symbol _ir_am_plr=.bss:0xe4,global "${weak[@]}" "$v.named" "$v.base10"
done
link() {
 local name=$1
 shift
 i960-elf-ld -r -Map "$name.map" -o "$name.o" "$@"
 test -z "$(i960-elf-nm -u "$name.o")"
 i960-elf-objdump -dr "$name.o" > "$name.dump"
}
link ir20 full.base10 "${ir[@]}"
link gcc20 hot.base10 "${gcc[@]}"
link gcc10 full.base10 "${gcc[@]}"
