#!/bin/sh
set -eu
i960-elf-as -o boot.o /port/ports/rtems/boot.S
i960-elf-ld -Ttext=0xfeff0000 -e _start -o boot.elf boot.o
i960-elf-objcopy -O binary boot.elf boot.bin
i960-elf-nm -n boot.elf >boot.sym
i960-coff-gcc -mrp -Os -fno-builtin -ffreestanding -c rest.i -o score_chain.o
cp accele160/librtems-bounded.a mixed.a
i960-elf-ar rcs mixed.a score_chain.o
i960-elf-ld -T /i960/rtems/accele160/link.ld -Map=mixed.map -o mixed.elf \
    accele160/app.o accele160/context.o accele160/libc.o accele160/start.o chain.o mixed.a
i960-elf-objcopy -O binary mixed.elf mixed.bin
i960-elf-nm -n mixed.elf >mixed.sym
i960-elf-objdump -dr mixed.elf >mixed.dis
i960-elf-size accele160/kernel.elf mixed.elf
# Link the exact two initializer objects at the interpreter's test address.
for variant in gcc ir960; do
    obj=accele160/score_chain.o
    if [ "$variant" = ir960 ]; then obj=chain.o; fi
    i960-elf-ld -Ttext=0x100000 -e __Chain_Initialize -o "$variant.elf" "$obj"
    i960-elf-nm -n "$variant.elf" >"$variant.sym"
done
