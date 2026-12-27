#!/usr/bin/env bash
set -euo pipefail
export PATH=/work/tc/patched3/bin:$PATH
objects=()
while read -r name; do
    case "$name" in
      R_MapPlane|R_DrawSpanLow|AM_clipMline)
        i960-elf-as -o "$name.ir.obj" "$name.ir.s" ;;
    esac
    objects+=("$name.ir.obj")
done < targets
i960-elf-ld -r -Map final.map -o final.o full.base10 "${objects[@]}"
test -z "$(i960-elf-nm -u final.o)"
i960-elf-objdump -dr final.o > final.dump
