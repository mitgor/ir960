#!/bin/sh
set -eu
export IR960_REVIEWED_GZIP=1
./front -S --emit-ir -w -O2 /port/ports/rtems/gzip/codec.c > codec.ir
if [ "${1:-}" = --tuned ]; then
    ./front -S --emit-ir -w -O2 wrappers.c > wrappers.ir
fi
