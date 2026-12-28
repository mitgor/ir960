#!/bin/sh
set -eu
variant=$1
case "$variant" in
    bootstrap)
        for f in app.c seed.c /port/ports/rtems/selfhost/worker.c; do
            i960-coff-gcc -mrp -Os -ffreestanding -fno-builtin -DI960_TARGET -D__rtems__ -DUSE_INLINES \
                -I. -I../accele160/include -I../newlib-1.11.0/newlib/libc/include -c "$f"
        done
        compiler=seed.o ;;
    resident)
        i960-elf-as -o resident.o resident.s
        compiler=resident.o ;;
    *) exit 2 ;;
esac
i960-elf-ld -T /i960/rtems/accele160/link.ld -Map="$variant.map" -o "$variant.elf" \
    app.o ../accele160/context.o ../accele160/libc.o ../accele160/start.o \
    ../chain.o "$compiler" worker.o ../nine/mixed.a
i960-elf-objcopy -O binary "$variant.elf" "$variant.bin"
i960-elf-nm -n "$variant.elf" >"$variant.sym"
i960-elf-size "$compiler" worker.o "$variant.elf"
