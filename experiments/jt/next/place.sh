#!/usr/bin/env bash
# Replay only the original twelve training views for object placement.
set -euo pipefail
d=$(cd "$1" && pwd)
x=$(cd "$2" && pwd)
tc=${I960_TC:-${I960_WORK:-$HOME/Documents/i960-doom-repro-20261129}/tc}
pypy3 experiments/jt/auto/trace.py "$x" compact >"$x/train.log" 2>&1
# Resolve container paths without writing to the retained workspace.
mkdir -p "$x/order/six"
while read -r tag path; do
    [[ $tag == LOAD ]] || continue
    case $path in
        /out/*) continue ;;
        ../*) sub=${path#../}; sub=${sub%%/*}; ln -sfn "$d/$sub" "$x/order/$sub" ;;
        *) ln -sfn "$d/six/$path" "$x/order/six/$path" ;;
    esac
done < "$x/compact.map"
sed 's@/out/@../../@g' "$x/compact.map" > "$x/host.map"
python3 tools/cache_order.py "$x/host.map" "$x/compact.lines" "$x/host.rsp" --starts 6 --cwd "$x/order/six" > "$x/order.json"
sed 's@^\.\./\.\./@/out/@' "$x/host.rsp" > "$x/compact.rsp"
head -6 "$x/order.json"
docker run --network none --pull never --rm --platform linux/amd64 \
    -v "$tc:/work/tc:ro" -v "$d:/doom:ro" -v "$x:/out" -w /doom/six \
    -e PATH=/work/tc/patched3/bin:/usr/local/bin:/usr/bin:/bin \
    i960-repro-toolchain:22.04 bash -ec '
    i960-elf-ld -r -Map /out/compact-placed.map -o /out/compact.o @/out/compact.rsp
    test -z "$(i960-elf-nm -u /out/compact.o)"'

python3 experiments/jt/next/loops.py "$x/compact.o" "$x/compact-placed.map"
