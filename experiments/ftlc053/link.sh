#!/usr/bin/env bash
set -euo pipefail
for f in jt/*.ir.s; do i960-elf-as -o "${f%.s}.o" "$f"; done
# Freeze placement. Swift's specialized objects stay fixed. Only its
# unspecialized JT inputs are compiled by the candidate frontend.
cd /doom/six
for v in port portSwift; do
    rsp=../jtdata/new.rsp
    if [[ $v == portSwift ]]; then rsp=../jtauto/hybrid.rsp; fi
    sed -E 's#^\.\./(jtdata|jtcost/jt|jtbench/jt)/#/out/jt/#' "$rsp" > "/out/$v.rsp"
    test "$(wc -l < "/out/$v.rsp")" = 30
    i960-elf-ld -r -Map "/out/$v.map" -o "/out/timing/$v.o" "@/out/$v.rsp"
    test -z "$(i960-elf-nm -u "/out/timing/$v.o")"
done
cd /out/gzip
i960-elf-as -o codec.o ir.s
i960-elf-objcopy --prefix-symbols=_ir codec.o ir.o
i960-elf-ld -Ttext=0x100000 -e _ir_gz_encode -o port.elf ir.o
i960-elf-nm -n port.elf > port.sym
i960-elf-size ir.o
cd /out/nine
# Mirror only the link inputs needed by the original kernel script.
ln -s /rt/ten/all_o2 /rt/ten/all_unrolled ../ten/
ln -s /rt/accele160 /rt/chain.o /rt/mixed.a ..
sh /port/ports/rtems/nine/link.sh
unlink ../ten/all_o2
unlink ../ten/all_unrolled
unlink ../accele160
unlink ../chain.o
unlink ../mixed.a
