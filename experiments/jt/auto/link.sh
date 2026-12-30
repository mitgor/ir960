#!/usr/bin/env bash
set -euo pipefail
export PATH=/work/tc/patched3/bin:$PATH
cd six
for v in hybrid cost; do
    path=../jtauto/$v
    i960-elf-ld -r -Map "$path-auto.map" -o "$path-auto.o" "@$path.rsp"
    test -z "$(i960-elf-nm -u "$path-auto.o")"
done
