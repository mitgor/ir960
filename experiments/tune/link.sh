#!/bin/bash
set -euo pipefail
export PATH=/work/tc/patched3/bin:$PATH
objects=()
while read -r n; do
    case "$n" in
      R_RenderSegLoop|AM_drawFline) i960-elf-as -o "$n.ir.obj" "$n.ir.s" ;;
    esac
    objects+=("$n.ir.obj")
done < targets
i960-elf-ld -r -Map tuned.map -o tuned.o full.base10 "${objects[@]}"
test -z "$(i960-elf-nm -u tuned.o)"
i960-elf-objdump -dr tuned.o > tuned.dump
# Replicate the previous exploratory five winners. Swap only the two
# optimized functions for the seven-function selection.
for v in mix seven; do
    objects=()
    while read -r n; do
        case "$n" in
            AM_drawWalls|R_DrawColumnLow|R_DrawMaskedColumn|R_MakeSpans|V_DrawPatch) compiler=ir ;;
            AM_drawFline|R_RenderSegLoop)
                compiler=gcc
                if [[ $v == seven ]]; then compiler=ir; fi ;;
            *) compiler=gcc ;;
        esac
        objects+=("$n.$compiler.obj")
    done < targets
    i960-elf-ld -r -Map "$v.map" -o "$v.o" full.base10 "${objects[@]}"
    test -z "$(i960-elf-nm -u "$v.o")"
done
