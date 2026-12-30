#!/usr/bin/env bash
set -euo pipefail
d=$(cd "$1" && pwd)
x=$(cd "$2" && pwd)
dir=experiments/jt/compact
mkdir -p "$x/verify"
cp "$x"/{ld,nm} "$x/verify/"
cp "$d"/swift/{slim,gcc30}.168.1.json.elf{,.map} "$x/verify/"
# Feed the tested ELF to the candidate slot of the existing Swift suite.
for ext in elf elf.map; do
    cp "$x/compact.640.1.json.$ext" "$x/verify/swift.168.1.json.$ext"
done
pypy3 experiments/swift/direct.py "$x/verify"
pypy3 "$dir/probes.py" "$x"
python3 "$dir/record.py" "$x"
