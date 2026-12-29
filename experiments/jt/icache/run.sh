#!/usr/bin/env bash
set -euo pipefail
d=$(cd "${1:?archived Doom build}" && pwd)
cd "$(dirname "$0")/../../.."
export PYTHONPATH=. IR960_OFFLINE=1
export I960_WORK=${I960_WORK:-$HOME/Documents/i960-doom-repro-20261129}
export I960_ROOT=$(cd "${I960_ROOT:-../i960}" && pwd)
dir=experiments/jt/icache
mkdir -p build
out=$(mktemp -d "$PWD/build/icache.XXXXXXXX")
echo "Output $out"
mkdir "$out"/{next,timed,tag,local}
for v in next timed; do cp "$d"/jtdata/{ld,nm} "$out/$v/"; done
cp "$d/jtdata/o3.o" "$out/timed/"
bash experiments/jt/next/build.sh "$d" "$out/next"
bash experiments/jt/next/place.sh "$d" "$out/next"
cp "$out/next/compact.o" "$out/timed/next.o"
for v in tag local; do
    bash "$dir/build.sh" "$d" "$out/$v" "$v"
    cp "$out/$v/compact.o" "$out/timed/$v.o"
done
bash "$dir/time.sh" "$out/timed"
mkdir "$out"/{paired,fall}
bash "$dir/build.sh" "$d" "$out/fall" fall
cp "$out/timed"/{ld,nm,next.o} "$out/paired/"
cp "$out/fall/compact.o" "$out/paired/fall.o"
bash "$dir/paired.sh" "$out/paired"
bash "$dir/verify.sh" "$d" "$out/timed" tag local
bash "$dir/verify.sh" "$d" "$out/paired" fall
python3 "$dir/record.py" "$out/timed" "$out/paired"
