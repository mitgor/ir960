#!/bin/sh
set -eu
n=/port/ports/rtems/native
for file in native-app.c "$n/native.c" "$n/selftest.c"; do
    i960-coff-gcc -mrp -Os -ffreestanding -fno-builtin -DI960_TARGET -D__rtems__ -DUSE_INLINES \
        -I. -I../accele160/include -I../newlib-1.11.0/newlib/libc/include -c "$file"
done
i960-elf-as -o encoder.o encoder.s
i960-elf-ld -T /i960/rtems/accele160/link.ld -Map=native-task.map -o native-task.elf \
    native-app.o ../accele160/context.o ../accele160/libc.o ../accele160/start.o \
    ../chain.o native.o encoder.o selftest.o ir.a
i960-elf-objcopy -O binary native-task.elf native-task.bin
i960-elf-nm -n native-task.elf >native-task.sym
i960-elf-size native.o encoder.o selftest.o native-task.elf
