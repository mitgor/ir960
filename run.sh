#!/usr/bin/env bash
# Build the modified front end in a throwaway tree. No remote PC or card access.
set -euo pipefail
port=$(cd "$(dirname "$0")" && pwd)
work=${I960_WORK:-"$HOME/Documents/i960-doom-repro-20261129"}
source_dir=${FTLC_SOURCE:-"$work/src/ftlc"}
rev=17864652475cad8da4daf2b5b71571fd75eecd27
mkdir -p "$work/var"
out=$(mktemp -d "$work/var/ir960.XXXXXXXX")
echo "Build directory $out" >&2
mkdir "$out/source"
git -C "$source_dir" archive "$rev" | tar -xf - -C "$out/source"
cp "$source_dir/ftlc-a64-linux" "$out/source/"
(
    cd "$out/source"
    grep '  ftlc-a64-linux$' checksums.txt | shasum -a 256 -c - >&2
    chmod +x ftlc-a64-linux
    patch -p1 < "$port/volatile.patch" >&2
)
front=(docker run --rm --pull never --platform linux/arm64 --network none -v "$out/source:/src"
       -v "$port:/port:ro" -w /src -e FTLC_NOCACHE=1 -e CXX=./ftlc-a64-linux alpine:3.22)
"${front[@]}" sh /port/build-front.sh
case ${1:-} in
    --engine|--top10|--tune|--three|--next|--four|--six|--cross|--pairs|--views|--frames|--median|--fast|--lean|--slim|--swift)
        cd "$port"
        exec bash experiments/engine/study.sh "$out" "$work" "$1"
        ;;
esac
if [[ ${1:-} == --study ]]; then
    cd "$port"
    exec bash experiments/study.sh "$out" "$work"
fi
exports=(frame_fnv:pi stage_frame:ppi column:pppiii ready_index:i ring_space:iii copy_page:pp checked_page:ppi)
flags=()
for spec in "${exports[@]}"; do flags+=("-Wl,--export=${spec%:*}"); done
"${front[@]}" env IR960_UNROLL="${IR960_UNROLL:-a}" ./cross/ir960-front -O2 --emit-ir -mexec-model=reactor "${flags[@]}" /port/kernels.c > "$out/input.ir"
python3 "$port/ir960.py" "$out/input.ir" "${exports[@]}" > "$out/ir960.s"
docker run --rm --pull never --platform linux/amd64 --network none -v "$work/tc:/work/tc:ro" \
    -v "$port:/port:ro" -v "$out:/out" i960-repro-toolchain:22.04 sh /port/assemble.sh
pypy3 "$port/bench.py" "$out" | tee "$out/results.json"
