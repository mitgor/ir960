#!/usr/bin/env bash
set -euo pipefail
out=$(cd "${1:?pass the directory used for gzip/run.sh --tuned}" && pwd)
cd "$(dirname "$0")/../../../.."
tc=${I960_TC:-"${I960_WORK:-$HOME/Documents/i960-doom-repro-20261129}/tc"}
root=$(cd "${I960_ROOT:-../i960}" && pwd)
export PYTHONPATH=.
port=ports/rtems/gzip
cmp "$port/tuned.json" "$out/gzip-opt/results.json"
steps=$(python3 "$port/study/probe.py" "$out")
for step in $steps; do
    echo "Measuring through $step"
    docker run --rm --pull never --network none --platform linux/amd64 \
        --user "$(id -u):$(id -g)" -v "$tc:/work/tc:ro" -v "$root:/i960:ro" \
        -v "$PWD:/port:ro" -v "$out:/out" -w "/out/jx-$step" \
        -e PATH=/work/tc/patched3/bin:/usr/local/bin:/usr/bin:/bin \
        i960-repro-toolchain:22.04 sh "/port/$port/link.sh" --tuned
    python3 "$port/boundaries.py" "$out/jx-$step"
    python3 "$port/record.py" "$out/jx-$step" "$root/rtems/accele160/emulator" --tuned
done
python3 "$port/study/probe.py" "$out" --results
cmp "$port/study/results.json" "$out/jx-study.json"
