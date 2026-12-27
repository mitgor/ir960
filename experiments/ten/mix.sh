#!/bin/bash
# Keep exploratory selection out of the three timed comparisons.
set -euo pipefail
out=$1
python3 experiments/ten/select_mix.py "$out"
docker run --rm --pull never --network none --platform linux/amd64 -v "$I960_WORK/tc:/work/tc:ro" \
    -v "$out:/out" -w /out i960-repro-toolchain:22.04 bash -ec '
    mapfile -t objects < mix.objects
    /work/tc/patched3/bin/i960-elf-ld -r -Map mix.map -o mix.o full.base10 "${objects[@]}"
    test -z "$(/work/tc/patched3/bin/i960-elf-nm -u mix.o)"'
bash experiments/ten/run.sh "$out" mix.1
python3 experiments/ten/record.py "$out" --mix
