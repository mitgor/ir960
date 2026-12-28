# Standalone IR960 with 80960JT policies

[All studies](../docs/improvements.md) · [Roadmap](../ROADMAP.md#80960jt-speed-mode) · [How to use --jt](../docs/compiler.md#jt-speed-mode) · [Results](jt.json)

IR960 now has an experimental `--jt` mode. It applies the [JT policies](../jt.py) to validated IR. The compiler and its [ELF driver](../tools/ir960-cc) work independently of RTEMS. Measurements below count guest instructions. Intel's [instruction costs](../docs/i960/optimization.md) motivated the choices. Board timing and the net effects of cache pressure remain open.

These are the initial results. The [follow-up](jt-replay.md) updates the page-copy policy, adds an opt-in codec build and measures Doom. The kernel runner now checks the [updated receipt](jt-copy.json).

## Seven standalone kernels

The [runner](../experiments/jt/run.sh) uses the adaptive exporter, the same seven inputs and the same patched3 GCC 3.3.6 configurations as the [default benchmark](current.json). The IR hash, both GCC builds, GCC caller and default IR960 assembly match the original hashes. The functional interpreter ran 540 differential checks per build, including 16 through the GCC caller. The [extra checks](../experiments/jt/verify.py) ran 728 calls covering byte extraction, profiled bit branches with phi values and signed and unsigned comparisons. The two page routines produced exactly 4,096 expected volatile word accesses in the original order.

| Workload | GCC -O2 | GCC -O2 unrolled | Default IR960 | IR960 --jt |
|---|---:|---:|---:|---:|
| FNV, 64,768 bytes | 388,620 | 242,891 | 242,893 | 242,892 |
| Stage, 64,768 bytes | 518,156 | 323,851 | 291,469 | 291,468 |
| Column, 200 pixels | 1,807 | 1,362 | 1,285 | 1,284 |
| Ready index, 161 calls | 3,602 | 3,602 | 2,866 | 2,866 |
| Ring space, 256 calls | 2,304 | 2,304 | 1,024 | 1,024 |
| Copy 16 pages | 65,648 | 50,224 | 41,056 | 49,264 |
| Copy and checksum 16 pages | 295,024 | 282,768 | 270,480 | 278,688 |
| Linked span in bytes | 528 | 1,344 | 1,296 | 1,280 |

The linked span shrank by 16 bytes. The pointer conversion adds two advances per unrolled page iteration and retains the original index. As a result, plain copies use 19.99% more instructions and checksummed copies use 3.03% more. The main copy loop now uses simple pointer offsets for eight memory operations per iteration. Whether this trade pays off on a JT core requires a hardware test. Keep the default for an instruction-count target. No external branch profile was used in the table.

## Gzip

The [board emulator run](../ports/rtems/gzip/jt.json) uses the same [14 functions](../ports/rtems/gzip/codec.c), four 4 KiB inputs, RTEMS worker and original resident compiler as the [first benchmark](../ports/rtems/gzip/results.json). The JT column uses the general policies on the original reviewed FTLC module, including the byte extraction rule. It uses no codec-specific assembly or Huffman tables added by IR960. All four GCC controls and the resident compiler matched their baseline measurements.

| Build | Compression | Decompression | Codec bytes |
|---|---:|---:|---:|
| GCC -O3 -funroll-loops | 1,148,005 | 940,226 | 7,328 |
| Original general IR960 | 1,220,861 | 1,053,726 | 8,832 |
| General IR960 --jt | 798,759 | 936,011 | 8,144 |
| [Codec-specific tuned build](../ports/rtems/gzip/tuned.md) | 675,616 | 484,867 | 5,632 |
| [Six experimental rewrites](../ports/rtems/gzip/study/README.md) | 551,849 | 372,434 | 5,648 |

The general mode reduced compression by 34.57%, decompression by 11.17% and code size by 7.79% versus the original general build. Relative to unrolled GCC -O3 it used 30.42% fewer compression instructions and 0.45% fewer decompression instructions in aggregate, with 11.14% more code. GCC still wins decompression on noise. Keep the specialized results separate when comparing compilers.

The byte streams matched across compilers. System gzip and Python zlib verified every measured member. Additional tests passed 47 round trips, an external fixed block and 48 corrupted CRCs. The four inputs guided development. Independent corpora, general GNU gzip and hardware throughput remain untested.

## Reproduce

After [building the exporter](../README.md#compile-c), set `I960_TC` to the prepared cross-toolchain directory containing `patched3/bin` and use the local Docker images in the [benchmark guide](../docs/benchmarks.md). The first command only needs the compiler workspace and toolchain. The optional second command uses the output directory from the [original RTEMS self-hosting build](../ports/rtems/selfhost/README.md#reproduce-offline).

```sh
experiments/jt/run.sh
ports/rtems/gzip/run.sh "$out" --jt
```
