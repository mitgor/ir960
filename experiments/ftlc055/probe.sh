#!/usr/bin/env bash
set -euo pipefail
out=$(cd "$1" && pwd)
rt=$(cd "$2" && pwd)
dir=experiments/ftlc055
docker run --rm --pull never --network none -v "$out:/work" -v "$rt:/old:ro" \
    -v "$PWD/build/ir960-rtems-front:/front:ro" -v "$PWD/$dir:/src:ro" \
    -w /work -e FTLC_NOCACHE=1 -e FTLC_VERIFY_IR=1 alpine:3.22 sh -ec '
    if /front -S --emit-ir -O2 /src/invalid.c > invalid.ir 2> invalid.log; then exit 1; fi
    grep -q "error: switch condition" invalid.log
    for f in wkspace thread heapallocate threadsetpriority threadstart threadq heap watchdog object; do
        /front -DI960_TARGET -D__rtems__ -DUSE_INLINES -I/old/accele160/include \
            -I/old/newlib-1.11.0/newlib/libc/include -E "/old/rtems-4.6.6/cpukit/score/src/$f.c" > "$f.i"
        test -s "$f.i"
    done
    grep -q _Heap_Initialize heap.i
    for n in a 4 8; do
        IR960_UNROLL=$n /front -S --emit-ir -O2 /src/probe.c > "probe.$n.ir"
    done'
for n in a 4 8; do
    python3 "$dir/probe.py" lower "$out" "$n"
done
docker run --rm --pull never --network none --platform linux/amd64 \
    -v "$I960_WORK/tc:/work/tc:ro" -v "$out:/out" -v "$PWD/$dir:/src:ro" -w /out \
    -e PATH=/work/tc/patched3/bin:/usr/local/bin:/usr/bin:/bin \
    i960-repro-toolchain:22.04 bash -ec '
    i960-coff-gcc -mrp -ffreestanding -c /src/layout.c -o layout.o
    i960-elf-objcopy -O binary -j .data layout.o mask.bin
    i960-elf-as -o support.o /src/support.s
    for n in a 4 8; do
        i960-elf-as -o "probe.$n.o" "probe.$n.s"
        i960-elf-ld -Ttext=0x100000 -e _forward -o "probe.$n.elf" "probe.$n.o" support.o
        i960-elf-nm -n "probe.$n.elf" >"probe.$n.sym"
    done'
for n in a 4 8; do
    python3 "$dir/probe.py" run "$out" "$n"
done
