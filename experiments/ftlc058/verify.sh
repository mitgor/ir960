#!/usr/bin/env bash
# Compare fresh 0.5.8 output with the archived 0.5.5 study without changing it.
set -euo pipefail
export PYTHONPATH=. IR960_OFFLINE=1
unset IR960_REVIEWED_GZIP IR960_MODULES IR960_RTEMS
if [[ $# == 0 ]]; then
    mkdir -p build
    out=$(mktemp -d "$PWD/build/ftlc058.XXXXXXXX")
elif [[ $# == 4 ]]; then
    d=$(cd "$1" && pwd)
    r=$(cd "$2" && pwd)
    old=$(cd "$3" && pwd)
    mkdir "$4"
    out=$(cd "$4" && pwd)
else
    echo "Usage: $0 [DOOM_BUILD RTEMS_BUILD OLD_STUDY NEW_OUTPUT]" >&2
    exit 2
fi
echo "Build directory $out"
python3 tools/check-ftlc.py --local vendor/ftlc
bash tools/build-frontend.sh
IR960_UNROLL=a python3 tools/compile-c.py kernels.c frame_fnv:pi stage_frame:ppi \
    column:pppiii ready_index:i ring_space:iii copy_page:pp checked_page:ppi >"$out/kernels.s"
python3 - "$out/kernels.s" <<'PY'
import hashlib, json, sys
from pathlib import Path
actual = hashlib.sha256(Path(sys.argv[1]).read_bytes()).hexdigest()
expected = json.loads(Path("results/current.json").read_text())["sha256"]["ir960.s"]
if actual != expected:
    sys.exit(f"Assembly mismatch {actual} (expected {expected})")
print("Seven-kernel assembly matched", actual)
PY
bash experiments/ftlc058/range.sh
if [[ $# == 0 ]]; then exit 0; fi
dir=experiments/ftlc055
IR960_MODULES=1 bash tools/build-frontend.sh
IR960_RTEMS=1 bash tools/build-frontend.sh
bash "$dir/probe.sh" "$out" "$r"
bash experiments/ftlc053/build.sh "$d" "$r" "$out/new"
bash "$dir/render.sh" "$d" "$out" "$old/timed/port.o"
cmp "$out/timed/port.o" "$old/timed/port.o"
cmp "$out/timed/o3.o" "$old/timed/o3.o"
python3 - "$old" "$out" <<'PY'
from pathlib import Path
import sys
from experiments.ftlc058.review import verify_renderer
old, new = map(Path, sys.argv[1:])
verify_renderer(old / "new", new / "new")
PY
mkdir "$out/rt"
python3 "$dir/prepare.py" "$r" "$out/rt" "$out/new"
cmp "$out/rt/codec/ir.s" "$old/rt/codec/ir.s"
compare_set() {
    local expected=$1 file
    shift
    test "$#" -eq "$expected"
    for file in "$@"; do cmp "$file" "$old/${file#"$out/"}"; done
}
compare_set 29 "$out"/new/jt/*.ir.o
compare_set 9 "$out"/rt/next/*.s
echo "Matched the seven kernels, 29 Doom objects, linked engine, codec and nine RTEMS assembly files."
