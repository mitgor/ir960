#!/usr/bin/env bash
# Inputs are the two completed offline studies used for a0fb296.
set -euo pipefail
d=$(cd "${1:?archived Doom directory}" && pwd)
r=$(cd "${2:?archived RTEMS directory}" && pwd)
cd "$(dirname "$0")/../../.."
export PYTHONPATH=. IR960_OFFLINE=1
export I960_WORK=${I960_WORK:-$HOME/Documents/i960-doom-repro-20261129}
export I960_ROOT=$(cd "${I960_ROOT:-../i960}" && pwd)
dir=experiments/jt/next
mkdir -p build
x=$(mktemp -d "$PWD/build/next.XXXXXXXX")
echo "Output $x"
mkdir "$x"/{prior,full,next,timed,rt}
src="$I960_ROOT/rtems/accele160/emulator"
bash "$dir/kernel.sh" "$x/rt"
bash "$dir/link.sh" "$r" "$x/rt"
python3 "$dir/measure.py" kernel "$r" "$x/rt" "$src"
python3 "$dir/measure.py" record "$x/rt" "$src"
pypy3 "$dir/measure.py" gzip "$r" "$x/rt"
cp "$d/jtdata/o3.o" "$x/timed/"
for v in prior full next timed; do cp "$d"/jtdata/{ld,nm} "$x/$v/"; done
bash experiments/jt/compact/build.sh "$d" "$x/prior"
bash experiments/jt/compact/place.sh "$d" "$x/prior"
cp "$x/prior/compact.o" "$x/timed/"
for v in full next; do
    bash "$dir/build.sh" "$d" "$x/$v" "$v"
    bash "$dir/place.sh" "$d" "$x/$v"
    cp "$x/$v/compact.o" "$x/timed/$v.o"
done
cp "$x/next/order.json" "$x/timed/"
bash "$dir/time.sh" "$x/timed"
bash "$dir/verify.sh" "$d" "$x/timed"
python3 "$dir/record.py" "$x/timed" "$x/rt"
