#!/usr/bin/env bash
# Needs completed JT data and packed gzip workspaces. Keep both controls intact.
set -euo pipefail
d=$(cd "${1:?archived Doom directory}" && pwd)
r=$(cd "${2:?RTEMS output directory}" && pwd)
cd "$(dirname "$0")/../../.."
export PYTHONPATH=.
export I960_WORK=${I960_WORK:-$HOME/Documents/i960-doom-repro-20261129}
export I960_ROOT=$(cd "${I960_ROOT:-../i960}" && pwd)
dir=experiments/jt/sprint
x=$(mktemp -d "$PWD/build/sprint.XXXXXXXX")
echo "Output $x"
cp "$d"/jtdata/{ld,nm,o3.o} "$x/"
cp "$d/jtdata/hybrid-auto.o" "$x/portSwift.o"
bash ports/rtems/gzip/run.sh "$r" --jt-compact
pypy3 "$dir/codec.py" "$r" "$x"
bash "$dir/build.sh" "$d" "$x"
bash "$dir/place.sh" "$d" "$x"
bash experiments/jt/cost/time.sh "$x" 1 o3 portSwift sprint
bash experiments/jt/cost/time.sh "$x" 2 sprint portSwift o3
bash experiments/jt/cost/time.sh "$x" 3 portSwift o3 sprint
mkdir "$x/verify"
cp "$x"/{ld,nm} "$x/verify/"
cp "$d"/swift/{slim,gcc30}.168.1.json.elf{,.map} "$x/verify/"
for ext in elf elf.map; do
    cp "$x/sprint.640.1.json.$ext" "$x/verify/swift.168.1.json.$ext"
done
pypy3 experiments/swift/direct.py "$x/verify"
pypy3 "$dir/probes.py" "$x"
python3 "$dir/record.py" "$x"
