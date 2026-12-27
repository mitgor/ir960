#!/bin/sh
# From the pinned FTLC checkout inside a Linux build container.
set -eu
cxx=${CXX:-g++}
mkdir -p cross/gen
flags="-fsigned-char -std=c++23 -O2 -w -Isrc -Icross/gen -DFTL_ARCH_WASM32 -DFTL_OS_WASI"
$cxx -fsigned-char -std=c++23 -O2 src/tools/mkembed.cpp -o cross/mkembed
cross/mkembed src cross/gen wasm32-wasi
$cxx $flags src/tools/mkimage.cpp -o cross/mkimage
cross/mkimage cross/gen/libimage.bin cross/gen/libimage_embed.cpp
$cxx $flags src/unity.cpp -static -o cross/ir960-front
