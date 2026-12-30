#!/usr/bin/env bash
# Supply the previous 0.4.28 exporter as the second argument for an A/B run.
set -euo pipefail
out=$(cd "$1" && pwd)
cd "$(dirname "$0")/../.."
tc=${I960_TC:-${I960_WORK:-$HOME/Documents/i960-doom-repro-20261129}/tc}
export PYTHONPATH=.
variants=(port)
cp build/ir960-front "$out/port.front"
if [[ -n ${2:-} ]]; then
    cp "$2" "$out/prior.front"
    variants+=(prior)
fi
for v in "${variants[@]}"; do
    docker run --rm --pull never --network none -v "$out:/out" -v "$PWD:/port:ro" -w /out \
        -e FTLC_NOCACHE=1 -e IR960_UNROLL=a alpine:3.22 "./$v.front" -O2 --emit-ir \
        -mexec-model=reactor -Wl,--export=pair -Wl,--export=range -Wl,--export=cases \
        /port/experiments/ftlc053/probe.c > "$out/$v.ir"
    specs=(pair:i range:i)
    if [[ $v == port ]]; then specs+=(cases:i); fi
    python3 ir960.py --jt "$out/$v.ir" "${specs[@]}" > "$out/$v.s"
    docker run --rm --pull never --network none --platform linux/amd64 \
        -v "$tc:/work/tc:ro" -v "$out:/out" -w /out \
        -e PATH=/work/tc/patched3/bin:/usr/local/bin:/usr/bin:/bin \
        i960-repro-toolchain:22.04 sh -ec '
        i960-elf-as -o "$1.o" "$1.s"
        i960-elf-ld -Ttext=0x100000 -e _pair -o "$1.elf" "$1.o"
        i960-elf-nm -n "$1.elf" > "$1.sym"' sh "$v"
done
python3 - "$out" "${variants[@]}" <<'PY'
from pathlib import Path
import sys
from bench import Image,blank
values = [50,87,4,15,67,90,147,40,77,45]
for variant in sys.argv[2:]:
    img = Image(variant,Path(sys.argv[1]))
    checks = {"pair": lambda i: int(i in (65,97)), "range": lambda i: int(65<=i<=90 or 97<=i<=122)}
    if variant == "port":
        checks["cases"] = lambda i: values[i] if i<len(values) else 85
    for name,expected in checks.items():
        steps = [img.execute(name,[i],expected(i),blank) for i in [*range(256),256,0x7fffffff,0x80000000,0xffffffff]]
        print(variant,name,len(steps),min(steps),max(steps))
        if variant == "port" and name != "cases":
            assert max(steps) <= {"pair":6,"range":7}[name]
PY
