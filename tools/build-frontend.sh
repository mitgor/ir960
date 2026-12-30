#!/usr/bin/env bash
# Build the IR exporter without the GCC toolchain or the Doom workspace.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
source_dir=${FTLC_SOURCE:-"$root/vendor/ftlc"}
[[ $source_dir = /* ]] || source_dir="$PWD/$source_dir"

rev=$(cat "$root/ftlc.rev")
if [[ ! $rev =~ ^[0-9a-f]{40}$ ]]; then
    echo "Invalid ftlc.rev" >&2
    exit 1
fi
if ! git -C "$source_dir" cat-file -e "$rev:src/unity.cpp" 2>/dev/null; then
    echo "Missing FTLC $rev. Run git submodule update --init vendor/ftlc or set FTLC_SOURCE." >&2
    exit 1
fi
case ${1:-} in
    --native) host=$(uname -sm) ;;
    '') host=$(docker info --format '{{.OSType}} {{.Architecture}}') ;;
    *) echo "Usage: $0 [--native]" >&2; exit 2 ;;
esac
case "$host" in
    [Ll]inux\ aarch64|[Ll]inux\ arm64) arch=a64; platform=linux/arm64 ;;
    [Ll]inux\ x86_64|[Ll]inux\ amd64) arch=x64; platform=linux/amd64 ;;
    *) echo "Need Linux arm64 or amd64, got $host" >&2; exit 1 ;;
esac
mkdir -p "$root/build"
tmp=$(mktemp -d "$root/build/front.XXXXXXXX")
trap 'rm -rf "$tmp"' EXIT
git -C "$source_dir" archive "$rev" | tar -xf - -C "$tmp"
name=ftlc-$arch-linux
bootstrap=${FTLC_BOOTSTRAP:-"$source_dir/$name"}
[[ $bootstrap = /* ]] || bootstrap="$PWD/$bootstrap"
cd "$tmp"
patch -p1 < "$root/volatile.patch"
patch -p1 < "$root/export.patch"
output=ir960-front
if [[ ${IR960_MODULES:-0} == 1 || ${IR960_RTEMS:-0} == 1 ]]; then
    output=ir960-module-front
    patch -p1 < "$root/experiments/ten/module.patch"
fi
if [[ ${IR960_RTEMS:-0} == 1 ]]; then
    output=ir960-rtems-front
    patch -p1 < "$root/ports/rtems/ten/layout.patch"
fi
if [[ -n ${FTLC_BOOTSTRAP:-} || -f "$bootstrap" ]]; then
    cp "$bootstrap" bootstrap
elif [[ ${IR960_OFFLINE:-0} == 1 ]]; then
    echo "Missing offline bootstrap $bootstrap" >&2
    exit 1
else
    curl -fsSL "https://rysana.com/ftlc/releases/0.5.5/$name" -o bootstrap
fi
python3 - "$name" "$root/tools/bootstrap-0.4.28.sha256" <<'PY'
import hashlib, pathlib, sys
checksums = pathlib.Path('checksums.txt').read_text().splitlines()
checksums += pathlib.Path(sys.argv[2]).read_text().splitlines()
allowed = {sha for sha, name in map(str.split, checksums) if name == sys.argv[1]}
if hashlib.sha256(pathlib.Path('bootstrap').read_bytes()).hexdigest() not in allowed:
    sys.exit('FTLC bootstrap checksum mismatch')
PY
chmod +x bootstrap
if [[ ${1:-} == --native ]]; then
    CXX=./bootstrap FTLC_NOCACHE=1 sh "$root/build-front.sh"
else
    docker run --rm --pull never --network none --platform "$platform" --user "$(id -u):$(id -g)" \
        -v "$tmp:/src" -v "$root/build-front.sh:/build-front.sh:ro" -w /src \
        -e FTLC_NOCACHE=1 -e CXX=./bootstrap alpine:3.22 sh /build-front.sh
fi
mv cross/ir960-front "$root/build/$output"
echo "Built build/$output for $platform"
