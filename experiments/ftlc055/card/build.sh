#!/usr/bin/env bash
set -euo pipefail
out=$(cd "$1" && pwd)
codec=$(cd "$2" && pwd)
here=$(cd "$(dirname "$0")" && pwd)
cp "$codec"/{ir,o3u}.o "$out/"
cp "$I960_ROOT/rtems/accele160/doom_ram/entry.S" "$out/"
python3 "$here/package.py" inputs "$out" "$codec"
docker run --network none --pull never --rm --platform linux/amd64 \
    -v "$I960_WORK/tc:/work/tc:ro" -v "$here:/src:ro" -v "$out:/out" -w /out \
    -e PATH=/work/tc/patched3/bin:/usr/local/bin:/usr/bin:/bin \
    i960-repro-toolchain:22.04 bash -ec '
    i960-coff-gcc -mrp -Os -fno-builtin -ffreestanding -I. -c /src/bench.c -o bench.o
    for v in card sim; do
        base=0xc0710000
        cp entry.S "$v.S"
        if [[ $v == sim ]]; then
            base=0x710000
            sed -i s/0xc06e0000/0x006e0000/ "$v.S"
        fi
        i960-coff-gcc -mrp -c "$v.S" -o "$v.o"
        i960-elf-ld --defsym origin=$base -T /src/bench.ld -Map "$v.map" -o "$v.elf" "$v.o" bench.o ir.o o3u.o
        i960-elf-objcopy -O binary "$v.elf" "$v.bin"
        i960-elf-nm -n "$v.elf" > "$v.sym"
        i960-elf-size "$v.elf"
    done'
PYTHONPATH="$PWD:$I960_ROOT/rtems/accele160/ram_loader" pypy3 "$here/package.py" verify "$out"
