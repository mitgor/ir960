#!/bin/sh
set -eu
for unit in wkspace thread heapallocate threadsetpriority threadstart threadq heap watchdog object; do
    i960-coff-gcc -DI960_TARGET -mrp -fno-builtin -ffreestanding -D__rtems__ -DUSE_INLINES \
        -I../accele160/include -I../newlib-1.11.0/newlib/libc/include -O2 -E -P \
        ../rtems-4.6.6/cpukit/score/src/"$unit.c" -o "$unit.i"
done
