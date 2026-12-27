#!/bin/sh
set -eu
cd /out/runner
for source in runner helper; do
    i960-coff-gcc -mrp -Os -fno-builtin -ffreestanding -DDOOM_HOIST_FRAME_FNV \
        -DDOOM_HOST_SAVES -DDOOM_TRACE_STALL -DDOOM_SELECT_FRAME_FNV -DDOOM_CONTINUOUS \
        -DDOOM_CACHE_UPPER -DDOOM_ENGINE_CACHED -DI960_TARGET -I . \
        -I /repo/rtems/accele160/doom_ram -c "src/$source.c" -o "$source.o"
done
for variant in original gcc ir; do
    mkdir -p "$variant"
    case $variant in
        original) set -- runner.o ;;
        gcc) set -- helper.o pages-gcc.o ;;
        ir) set -- helper.o pages-ir.o ;;
    esac
    i960-elf-ld -T src/runner.ld -Map "$variant/runner.map" -o "$variant/runner.elf" \
        runner_entry.o "$@" arena.o heap.o engine_blob.o
    i960-elf-objcopy -O binary "$variant/runner.elf" "$variant/runner.bin"
    i960-elf-nm -n "$variant/runner.elf" > "$variant/runner.symbols"
    i960-elf-objdump -d --stop-address=0xc0712500 "$variant/runner.elf" > "$variant/runner.dump"
done
