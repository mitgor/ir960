#!/usr/bin/env bash
# Build in a new directory. No SSH, PCI access or reboot.
set -euo pipefail
dir=experiments/ftlc055/card/doom
out=$1
timed=$2
mkdir "$out"
cp "$timed"/{port.o,o3.o,nm} "$out/"
bash "$dir/cross.sh" "$out" python3 /src/link.py /out
for n in 640 2000; do
    for v in port o3; do
        pypy3 "$dir/replay.py" "$out" "$v" "$n" >"$out/$v-$n.log"
    done
done
python3 "$dir/prepare.py" "$out" "$timed"
bash "$dir/cross.sh" "$out" bash /src/package.sh
