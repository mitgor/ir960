#!/bin/sh
set -eu
d=/port/ports/rtems/gzip
for f in app.c "$d/worker.c"; do
    i960-coff-gcc -mrp -Os -ffreestanding -fno-builtin -DI960_TARGET -D__rtems__ -DUSE_INLINES \
        -I. -I../accele160/include -I../newlib-1.11.0/newlib/libc/include -c "$f"
done
for v in gcc hot o3 o3u ir; do
    if [ "$v" = ir ]; then
        i960-elf-as -o codec.o ir.s
    else
        case "$v" in
            gcc) opt="-O2" ;;
            hot) opt="-O2 -funroll-loops" ;;
            o3) opt="-O3" ;;
            o3u) opt="-O3 -funroll-loops" ;;
        esac
        i960-coff-gcc -mrp -ffreestanding -fno-builtin $opt -c "$d/codec.c" -o codec.o
    fi
    i960-elf-objcopy --prefix-symbols="_$v" codec.o "$v.o"
done
printf '.text\n.globl _gzip_mark\n_gzip_mark:\nret\n' >mark.s
i960-elf-as -o mark.o mark.s
i960-elf-as -o resident.o resident.s
i960-elf-ld -T bench.ld -Map=bench.map -o bench.elf \
    app.o ../accele160/context.o ../accele160/libc.o ../accele160/start.o \
    ../chain.o resident.o worker.o mark.o gcc.o hot.o o3.o o3u.o ir.o ../nine/mixed.a
i960-elf-objcopy -O binary bench.elf bench.bin
i960-elf-nm -n bench.elf >bench.sym
i960-elf-size gcc.o hot.o o3.o o3u.o ir.o bench.elf
# Standalone copy for boundary checks in the functional interpreter.
if [ "${1:-}" = --tuned ]; then
    i960-elf-ld -Ttext=0x100000 -e _ir_gz_encode -o tuned.elf ir.o
    i960-elf-nm -n tuned.elf >tuned.sym
fi
