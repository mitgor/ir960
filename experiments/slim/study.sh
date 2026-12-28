#!/usr/bin/env bash
# Enter with the baseline and GCC rebuilt from the same translation units.
set -euo pipefail
out="$1/slim"
mkdir "$out"
echo "325k complete 3D frame benchmark $out"
cp "$1"/lean/{ld,nm,control.o} "$out/"
cp "$1"/lean/{lean,gcc30}.{o,sym,elf} "$out/"
python3 experiments/slim/lower.py "$1"
docker run --network none --pull never --rm --platform linux/amd64 \
    -v "$I960_WORK/tc:/work/tc:ro" -v "$PWD:/port:ro" -v "$1:/out" -w /out \
    i960-repro-toolchain:22.04 bash /port/experiments/slim/link.sh
if [[ ${2:-} == --swift ]]; then exec bash experiments/swift/study.sh "$1"; fi
pypy3 experiments/engine/check.py "$out" slim lean gcc30
bash experiments/tune/replay.sh "$out" control.512.1 slim.168.1 lean.168.1 gcc30.168.1 \
    slim.512.1 lean.512.1 gcc30.512.1
pypy3 experiments/slim/direct.py "$out"
bash experiments/views/time.sh "$out" slim lean
python3 experiments/slim/record.py "$out"
