#!/usr/bin/env bash
# Enter with the baseline and GCC rebuilt from the same translation units.
set -euo pipefail
out="$1/swift"
mkdir "$out"
echo "325k complete 3D frame benchmark $out"
cp "$1"/slim/{ld,nm,control.o} "$out/"
cp "$1"/slim/{slim,gcc30}.{o,sym,elf} "$out/"
python3 experiments/swift/lower.py "$1"
docker run --network none --pull never --rm --platform linux/amd64 \
    -v "$I960_WORK/tc:/work/tc:ro" -v "$PWD:/port:ro" -v "$1:/out" -w /out \
    i960-repro-toolchain:22.04 bash /port/experiments/swift/link.sh
pypy3 experiments/engine/check.py "$out" swift slim gcc30
bash experiments/tune/replay.sh "$out" control.512.1 swift.168.1 slim.168.1 gcc30.168.1 \
    swift.512.1 slim.512.1 gcc30.512.1
pypy3 experiments/swift/direct.py "$out"
bash experiments/views/time.sh "$out" swift slim
python3 experiments/swift/record.py "$out"
