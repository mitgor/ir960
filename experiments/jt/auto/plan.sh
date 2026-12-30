#!/usr/bin/env bash
set -euo pipefail
out=$1
for pair in hybrid:jtbench cost:jtcost; do
    v=${pair%:*}
    map=$out/${pair#*:}/$v.map
    python3 tools/cache_order.py "$map" "$out/jtauto/$v.lines" "$out/jtauto/$v.rsp" --cwd "$out/six" >"$out/jtauto/$v.plan.json"
    head -6 "$out/jtauto/$v.plan.json"
done
