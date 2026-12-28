#!/usr/bin/env bash
# Run from any directory. The platform checkout and toolchain are read-only.
set -euo pipefail
cd "$(dirname "$0")/../.."
root=$(cd "${I960_ROOT:-../i960}" && pwd)
work=${I960_WORK:-"$HOME/Documents/i960-doom-repro-20261129"}
export I960_TC=${I960_TC:-"$work/tc"}
emu="$root/rtems/accele160/emulator/build/accele160-emu"
[[ -x $emu ]] || { echo "Build the board emulator with $root/rtems/accele160/emulator/build.sh" >&2; exit 1; }
[[ -x build/ir960-front ]] || { echo "Run tools/build-frontend.sh first" >&2; exit 1; }
mkdir -p build/rtems
out=$(mktemp -d "$PWD/build/rtems/run.XXXXXXXX")
echo "RTEMS output $out"
tc=(docker run --rm --pull never --network none --platform linux/amd64
    --user "$(id -u):$(id -g)" -v "$I960_TC:/work/tc:ro" -v "$root:/i960:ro" -v "$PWD:/port:ro" -v "$out:/out"
    -w /out -e PATH=/work/tc/patched3/bin:/usr/local/bin:/usr/bin:/bin
    i960-repro-toolchain:22.04)
"${tc[@]}" sh -ec '
    ln -s /i960/artifacts/rtems-20261011/sources sources
    python3 -B /i960/rtems/build.py --profile accele160 --work /out \
        --cross /work/tc/patched3/bin/i960-coff- >gcc.log 2>&1 || { tail -30 gcc.log; exit 1; }
    unlink sources
    i960-coff-gcc -DI960_TARGET -mrp -Os -fno-builtin -ffreestanding -D__rtems__ \
        -DUSE_INLINES -Iaccele160/include -Inewlib-1.11.0/newlib/libc/include \
        -E -P rtems-4.6.6/cpukit/score/src/chain.c -o chain.i
'
python3 ports/rtems/extract.py "$out"
IR960_SAVE_IR="$out/chain.ir" IR960_UNROLL=a ports/rtems/ir960-cc \
    -o "$out/chain.o" "$out/chain.c" _Chain_Initialize:ppii
"${tc[@]}" sh /port/ports/rtems/link.sh
PYTHONPATH=. python3 ports/rtems/check.py "$out" "$emu"
