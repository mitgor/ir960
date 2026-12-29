#!/usr/bin/env bash
# Rebuild the previous control and evaluate the wide-loop candidate separately.
set -euo pipefail
d=$(cd "${1:?archived Doom build}" && pwd)
cd "$(dirname "$0")/../../.."
export PYTHONPATH=. IR960_OFFLINE=1
export I960_WORK=${I960_WORK:-$HOME/Documents/i960-doom-repro-20261129}
export I960_ROOT=$(cd "${I960_ROOT:-../i960}" && pwd)
dir=experiments/jt/icache
key=${2:-sparse}
case "$key" in live|sparse) ;; *) echo "Use live or sparse" >&2; exit 2 ;; esac
mkdir -p build
out=$(mktemp -d "$PWD/build/live.XXXXXXXX")
echo "Output $out"
mkdir "$out/next" "$out/$key"
for v in "$out" "$out/next"; do cp "$d"/jtdata/{ld,nm} "$v/"; done
bash experiments/jt/next/build.sh "$d" "$out/next"
bash experiments/jt/next/place.sh "$d" "$out/next"
bash "$dir/build.sh" "$d" "$out/$key" "$key"
for v in "$key" next; do cp "$out/$v/compact.o" "$out/$v.o"; done
bash "$dir/$key-time.sh" "$out"
bash "$dir/verify.sh" "$d" "$out" "$key"
python3 "$dir/live_report.py" "$out" "$key"
