#!/bin/sh
set -eu
mkdir -p cache
for v in gcc hot o3 o3u general jt tuned experimental jt_tuned cost packed; do
    case "$v" in
        gcc|hot|o3|o3u) folder=gzip-fast; prefix=$v ;;
        general) folder=gzip; prefix=ir ;;
        jt) folder=gzip-jt; prefix=ir ;;
        tuned) folder=gzip-opt; prefix=ir ;;
        experimental) folder=jx-selects; prefix=ir ;;
        cost) folder=gzip-cost; prefix=ir ;;
        packed) folder=gzip-packed; prefix=ir ;;
        jt_tuned) folder=gzip-fast; prefix=ir ;;
    esac
    i960-elf-ld -Ttext=0x100000 -e "_${prefix}_gz_encode" -o cache/$v.elf "$folder/$prefix.o"
    i960-elf-nm -n cache/$v.elf >cache/$v.sym
done
