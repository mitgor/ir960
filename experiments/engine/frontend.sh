#!/bin/sh
set -eu
for n in FixedMul doom_span doom_screen_copy boxes P_AproxDistance R_PointOnSide doom_nl_memcpy doom_nl_memset doom_column_c; do
    set -- "-Wl,--export=$n"
    if [ "$n" = boxes ]; then set -- -Wl,--export=M_ClearBox -Wl,--export=M_AddToBox; fi
    IR960_UNROLL=a ./front -O2 --emit-ir -mexec-model=reactor "$@" "$n.c" > "$n.ir"
done
for factor in 2 4; do
    IR960_UNROLL=$factor ./front -O2 --emit-ir -mexec-model=reactor -Wl,--export=doom_column_c doom_column_c.c > "column$factor.ir"
done
