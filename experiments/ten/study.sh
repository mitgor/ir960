#!/usr/bin/env bash
# Called from the repository root with the two previous images freshly rebuilt.
set -euo pipefail
out=$1
export PYTHONPATH="$PWD"
# Later studies reuse the same tuned images, skipping the initial ranking.
case ${2:-} in
    --next|--four|--six|--cross|--pairs|--views|--frames|--median|--fast|--lean|--slim|--swift) stage=next ;;
    --three) stage=three ;;
    --tune) stage=tune ;;
    *) stage=top10 ;;
esac
if [[ $stage == top10 ]]; then
    bash experiments/ten/run.sh "$out" full.1
    python3 experiments/ten/rank.py "$out"
fi
python3 experiments/ten/redirect.py "$out"
patch -d "$out/source" -p1 < experiments/ten/module.patch
common=(--rm --pull never --network none -v "$PWD:/port:ro" -v "$out:/out" -w /out)
tc=(docker run "${common[@]}" --platform linux/amd64 -v "$I960_WORK/tc:/work/tc:ro")
"${tc[@]}" -v "$I960_WORK/var/v20-patched3-mac/eng:/work/var/v20-patched3-mac/eng:ro" \
    -v "$I960_WORK/tree/game/doom:/work/tree/game/doom:ro" \
    -v "$I960_WORK/src/newlib-1.11.0:/work/src/newlib-1.11.0:ro" \
    i960-repro-toolchain:22.04 bash /port/experiments/ten/pre.sh
python3 experiments/ten/prepare.py "$out"
docker run "${common[@]}" --platform linux/arm64 -e FTLC_NOCACHE=1 -e CXX=./ftlc-a64-linux alpine:3.22 \
    sh -ec 'cd source; sh /port/build-front.sh; cd ..; sh /port/experiments/ten/frontend.sh'
"${tc[@]}" i960-repro-toolchain:22.04 bash /port/experiments/ten/gcc.sh
python3 experiments/ten/lower.py "$out"
"${tc[@]}" i960-repro-toolchain:22.04 bash /port/experiments/ten/link.sh
if [[ $stage != top10 ]]; then
    cp "$out/AM_drawFline.ir.s" "$out/AM_drawFline.previous.s"
    cp "$out/R_RenderSegLoop.ir.s" "$out/R_RenderSegLoop.previous.s"
    python3 experiments/ten/lower.py "$out" --tune
    "${tc[@]}" i960-repro-toolchain:22.04 bash /port/experiments/tune/link.sh
    if [[ $stage == three || $stage == next ]]; then
        python3 experiments/ten/lower.py "$out" --three
        "${tc[@]}" i960-repro-toolchain:22.04 bash /port/experiments/three/link.sh
        if [[ $stage == next ]]; then
            exec bash experiments/next/study.sh "$out" "$2"
        fi
        exec bash experiments/three/study.sh "$out"
    fi
    exec bash experiments/tune/study.sh "$out"
fi
bash experiments/ten/run.sh "$out" ir20.1 gcc10.1 gcc20.1 gcc10.2 gcc20.2 ir20.2 gcc20.3 ir20.3 gcc10.3
python3 experiments/ten/record.py "$out"
bash experiments/ten/mix.sh "$out"
