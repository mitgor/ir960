#!/usr/bin/env bash
set -euo pipefail
out=$1
for spec in FixedMul:ii doom_span:pppiiii doom_screen_copy:pp P_AproxDistance:ii R_PointOnSide:iip 'doom_nl_memcpy:ppi->p' 'doom_nl_memset:pii->p' doom_column_c:p; do
    name=${spec%:*}
    python3 ir960.py --internal --import-word FixedMul:ii "$out/$name.ir" "$spec" > "$out/$name.s"
done
python3 ir960.py "$out/boxes.ir" M_ClearBox:p M_AddToBox:pii > "$out/boxes.s"
for factor in 2 4; do
    python3 ir960.py --internal "$out/column$factor.ir" doom_column_c:p > "$out/column$factor.s"
done
