#!/usr/bin/env bash
# Rebuild the previous and current images in disjoint workspaces.
set -euo pipefail
d=$(cd "${1:?archived Doom directory}" && pwd)
cd "$(dirname "$0")/../../.."
export PYTHONPATH=.
export I960_WORK=${I960_WORK:-$HOME/Documents/i960-doom-repro-20261129}
export I960_ROOT=$(cd "${I960_ROOT:-../i960}" && pwd)
dir=experiments/jt/compact
prev=experiments/jt/sprint
x=$(mktemp -d "$PWD/build/compact.XXXXXXXX")
echo "Output $x"
mkdir "$x/prior"
cp "$d"/jtdata/{ld,nm,o3.o} "$x/"
cp "$d/jtdata/hybrid-auto.o" "$x/portSwift.o"
cp "$x"/{ld,nm} "$x/prior/"
bash "$prev/build.sh" "$d" "$x/prior"
bash "$prev/place.sh" "$d" "$x/prior"
cp "$x/prior/sprint.o" "$x/"
bash "$dir/build.sh" "$d" "$x"
bash "$dir/place.sh" "$d" "$x"
bash experiments/jt/cost/time.sh "$x" 1 compact sprint portSwift o3
bash experiments/jt/cost/time.sh "$x" 2 o3 portSwift sprint compact
bash "$dir/verify.sh" "$d" "$x"
