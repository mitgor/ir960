#!/bin/sh
set -eu
mkdir -p objects
for f in *.s; do
    i960-elf-as -o "objects/score_${f%.s}.o" "$f"
done
i960-elf-ld -T /port/ports/rtems/ten/probe.ld -e __Heap_Initialize -o ir-test.elf objects/*.o
i960-elf-nm -n ir-test.elf >ir-test.sym
for v in all_o2 all_unrolled mixed; do
    chain=
    if [ "$v" = mixed ]; then
        base=../accele160
        cp ../mixed.a "$v.a"
        chain=../chain.o
    else
        base=../ten/$v/accele160
        cp "$base/librtems-bounded.a" "$v.a"
    fi
    i960-elf-ar rcs "$v.a" objects/*.o
    i960-elf-ld -T /i960/rtems/accele160/link.ld -Map="$v.map" -o "$v.elf" \
        "$base/app.o" "$base/context.o" "$base/libc.o" "$base/start.o" $chain "$v.a"
    i960-elf-objcopy -O binary "$v.elf" "$v.bin"
    i960-elf-nm -n "$v.elf" >"$v.sym"
    i960-elf-size "$v.elf"
done
