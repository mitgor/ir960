#!/usr/bin/env bash
set -euo pipefail
out=$1
for spec in doom_screen_copy:pp doom_column_c:p; do
    n=${spec%:*}
    python3 ir960.py --jt --internal --import-word FixedMul:ii "$out/$n.ir" "$spec" > "$out/jtdata/$n.ir.s"
    grep '_packed:' "$out/jtdata/$n.ir.s"
done
