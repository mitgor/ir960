#!/usr/bin/env bash
set -euo pipefail
r=$(cd "$1" && pwd)
out=$(cd "$2" && pwd)
if [[ $# == 3 ]]; then
    python3 experiments/ftlc055/prepare.py "$r" "$out" "$3"
else
    python3 experiments/jt/next/work.py "$r" "$out"
fi
docker run --network none --pull never --rm --platform linux/amd64 \
  -v "$I960_ROOT:/i960:ro" -v "$I960_WORK/tc:/work/tc:ro" -v "$out:/out" -v "$r:/old:ro" -v "$PWD:/port:ro" -w /out \
  -e PATH=/work/tc/patched3/bin:/usr/local/bin:/usr/bin:/bin \
  i960-repro-toolchain:22.04 bash -ec '
  for v in prior next; do
    cd /out/$v
    base=/out/gcc/accele160
    cp "$base/librtems-bounded.a" all_o3.a
    for f in *.s; do i960-elf-as -o "score_${f%.s}.o" "$f"; done
    i960-elf-ar rcs all_o3.a score_*.o
    i960-elf-ld -T /i960/rtems/accele160/link.ld -Map=all_o3.map -o all_o3.elf \
        "$base/app.o" "$base/context.o" "$base/libc.o" "$base/start.o" all_o3.a
    i960-elf-objcopy -O binary all_o3.elf all_o3.bin
    i960-elf-nm -n all_o3.elf >all_o3.sym
    i960-elf-ld -T /port/ports/rtems/ten/probe.ld -e __Heap_Initialize -o ir-test.elf score_*.o
    i960-elf-nm -n ir-test.elf >ir-test.sym
  done
  cd /out/codec
  sed "s@\.\./accele160@/old/accele160@g;s@\.\./newlib-@/old/newlib-@g;s@\.\./chain.o@/old/chain.o@g;s@\.\./nine/@/old/nine/@g" /port/ports/rtems/gzip/link.sh >build.sh
  sh build.sh tuned'
