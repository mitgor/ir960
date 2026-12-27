#!/bin/sh
set -eu
front() { ./cross/ir960-front -O2 --emit-ir -mexec-model=reactor "$@"; }
front -Wl,--export=upper -Wl,--export=atomic_read /port/tests/reject.c > /out/reject.ir
front -Wl,--export=doom_column_c /out/doom/column.c > /out/column.c.ir
front -Wl,--export=fifo_base /out/fifo.c > /out/fifo.ir
set --
for n in 0 1 2 3 4 5 6 7 8; do set -- "$@" "-Wl,--export=bridge$n"; done
front "$@" /out/bridge.c > /out/bridge.ir
for f in 2 4 8 a; do
    export IR960_UNROLL=$f
    front -Wl,--export=frame_fnv -Wl,--export=stage_frame -Wl,--export=column \
        -Wl,--export=ready_index -Wl,--export=ring_space -Wl,--export=copy_page \
        -Wl,--export=checked_page /port/kernels.c > "/out/input$f.ir"
done
