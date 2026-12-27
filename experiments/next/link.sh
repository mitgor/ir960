#!/bin/bash
set -euo pipefail
export PATH=/work/tc/patched3/bin:$PATH
weak=()
ir=()
gcc=()
while read -r n; do
  weak+=("--weaken-symbol=_$n")
  ir+=("$n.ir.obj")
  gcc+=("$n.gcc.obj")
  for c in ir gcc; do
    i960-elf-as -o "$n.$c.obj" "$n.$c.s"
  done
done < next-targets
i960-elf-nm -u "${ir[@]}" "${gcc[@]}" | awk '$1=="U"{print $2}'|sort -u >next-needed
for v in final gcc20;do
 i960-elf-objcopy --globalize-symbols=next-needed "${weak[@]}" "$v.named" "$v.next"
done
link() {
 local name=$1
 shift
 i960-elf-ld -r -Map "$name.map" -o "$name.o" "$@"
 i960-elf-nm -u "$name.o"
 test -z "$(i960-elf-nm -u "$name.o")"
 i960-elf-objdump -dr "$name.o" > "$name.dump"
}
link ir30 final.next "${ir[@]}"
link matched final.next "${gcc[@]}"
link gcc30 gcc20.next "${gcc[@]}"
