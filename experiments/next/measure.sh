#!/usr/bin/env bash
set -euo pipefail
out=$1
case ${2:-} in
    ""|--next) candidate=ir30; control=matched; study=next ;;
    --four) candidate=opt; control=fourcc; study=four ;;
    *) exit 2 ;;
esac
runs=(control.640.1)
trial=0
for round in "$candidate $control gcc30" "$control gcc30 $candidate" "gcc30 $candidate $control"; do
    trial=$((trial+1))
    for variant in $round; do
        runs+=("$variant.2000.$trial" "$variant.640.$trial")
    done
done
runs+=(control.512.1)
for variant in "$control" gcc30 "$candidate"; do
    runs+=("$variant.168.1" "$variant.512.1")
done
bash experiments/tune/replay.sh "$out" "${runs[@]}"
# Complete all six orders for the short script. In the four-function
# study long trials also varied substantially, so balance both routes.
routes=(640)
if [[ $study == four ]]; then routes+=(2000); fi
for n in "${routes[@]}"; do
    bash experiments/tune/replay.sh "$out" \
        "gcc30.$n.4" "$control.$n.4" "$candidate.$n.4" \
        "$candidate.$n.5" "gcc30.$n.5" "$control.$n.5" \
        "$control.$n.6" "$candidate.$n.6" "gcc30.$n.6"
done
pypy3 "experiments/$study/direct.py" "$out"
python3 experiments/next/record.py "$out" "--$study"
