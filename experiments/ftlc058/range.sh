#!/usr/bin/env bash
# Requires the built 0.5.8 exporter and the offline i960 assembler image.
set -euo pipefail
tc=${I960_TC:-${I960_WORK:+$I960_WORK/tc}}
: "${tc:?Set I960_TC to the toolchain directory containing patched3/bin}"
out=$(mktemp -d "$PWD/build/range.XXXXXXXX")
python3 tools/compile-c.py --jt experiments/ftlc058/range.c bounded_length:i outside:i >"$out/range.s"
docker run --network none --pull never --rm --platform linux/amd64 \
    --user "$(id -u):$(id -g)" -v "$tc:/work/tc:ro" -v "$out:/out" -w /out \
    -e PATH=/work/tc/patched3/bin:/usr/local/bin:/usr/bin:/bin \
    i960-repro-toolchain:22.04 bash -ec '
    i960-elf-as -o range.o range.s
    i960-elf-ld -Ttext=0x100000 -e _bounded_length -o range.elf range.o
    i960-elf-nm -n range.elf >range.sym'
PYTHONPATH=. python3 - "$out" <<'PY'
from pathlib import Path
import sys
from bench import Image, blank
image = Image("range", Path(sys.argv[1]))
cases = [*range(8200), 0x7fffffff, 0x80000000, 0xfffffffe, 0xffffffff]
for n in cases:
    invalid = n < 20 or n > 8192
    image.execute("bounded_length", [n], 7 if invalid else n+3, blank)
    image.execute("outside", [n], int(invalid), blank)
print(len(cases)*2, "unsigned range checks passed")
PY
