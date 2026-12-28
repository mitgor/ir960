#!/bin/sh
set -eu
./front -S --emit-ir -w -O2 /port/ports/rtems/gzip/codec.c > codec.ir
