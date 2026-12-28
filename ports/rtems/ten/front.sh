#!/bin/sh
set -eu
for f in wkspace thread heapallocate threadsetpriority threadstart threadq heap watchdog object; do
    ./front -S --emit-ir -w -O2 "$f.c" >"$f.ir"
done
