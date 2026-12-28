#!/bin/sh
set -eu
for variant in gcc hot ir; do
    mkdir -p "$variant"
    cp ../mixed.a "$variant.a"
    for u in wkspace thread heapallocate threadsetpriority threadstart threadq heap watchdog object; do
        obj=$variant/score_$u.o
        if [ "$variant" = ir ]; then
            i960-elf-as -o "$obj" "$u.ir.s"
        else
            unroll=
            if [ "$variant" = hot ]; then unroll=-funroll-loops; fi
            i960-coff-gcc -mrp -fno-builtin -ffreestanding -O2 $unroll -c "$u.i" -o "$obj"
        fi
        i960-elf-ar rcs "$variant.a" "$obj"
    done
    i960-elf-ld -T /i960/rtems/accele160/link.ld -Map="$variant.map" -o "$variant.elf" \
      ../accele160/app.o ../accele160/context.o ../accele160/libc.o ../accele160/start.o ../chain.o "$variant.a"
    i960-elf-objcopy -O binary "$variant.elf" "$variant.bin"
    i960-elf-nm -n "$variant.elf" >"$variant.sym"
    i960-elf-objdump -dr "$variant.elf" >"$variant.dis"
    i960-elf-ld -T /port/ports/rtems/ten/probe.ld -e __Heap_Initialize -o "$variant-test.elf" "$variant"/*.o
    i960-elf-nm -n "$variant-test.elf" >"$variant-test.sym"
    i960-elf-size "$variant.elf"
done
