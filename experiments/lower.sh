#!/usr/bin/env bash
set -euo pipefail
out=$1
for f in 2 4 8 a; do
    mkdir -p "$out/v$f"
    cp "$out/input$f.ir" "$out/v$f/input.ir"
    python3 ir960.py "$out/input$f.ir" frame_fnv:pi stage_frame:ppi column:pppiii \
        ready_index:i ring_space:iii copy_page:pp checked_page:ppi > "$out/v$f/ir960.s"
done
mkdir -p "$out/vs"
cp "$out/inputa.ir" "$out/vs/input.ir"
python3 ir960.py --schedule "$out/inputa.ir" frame_fnv:pi stage_frame:ppi column:pppiii \
    ready_index:i ring_space:iii copy_page:pp checked_page:ppi > "$out/vs/ir960.s"
python3 ir960.py --import-word gcc0: "$out/pressure-call.ir" pressure_call:pi > "$out/pressure-call.s"
python3 ir960.py --internal "$out/column.c.ir" doom_column_c:p > "$out/doom.s"
python3 ir960.py "$out/inputa.ir" copy_page:pp checked_page:ppi > "$out/runner/pages-ir.s"
python3 ir960.py "$out/pressure.ir" pressure:pi > "$out/pressure.s"
python3 ir960.py "$out/fifo.ir" fifo_base:i > "$out/fifo.s"
args=()
sig=
for n in {0..8}; do
    args+=(--import-word "gcc$n:$sig")
    sig+=i
done
sig=
for n in {0..8}; do
    args+=("bridge$n:$sig")
    sig+=i
done
python3 ir960.py "$out/bridge.ir" "${args[@]}" > "$out/bridge.s"
sed -n '/^func __ftl_export\./,/^}/p' "$out/reject.ir" | diff -u tests/reject.ir -
sed -n '/^func __ftl_export\./,/^}/p' "$out/input2.ir" | diff -u tests/kernels.ir -
