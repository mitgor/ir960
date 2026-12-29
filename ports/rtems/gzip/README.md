# Gzip on i960 RTEMS

The [compact trial](../../../results/jt-sprint.md#gzip) uses a private scratch buffer, 16-bit match positions and a constant CRC table. Run `bash ports/rtems/gzip/run.sh "$out" --jt-compact` after the self-host build. The [receipt](compact.json) covers four 4 KiB members and the linked controls. The original workspace size is still required.

The [packed replay](../../../results/jt-cost.md) measures the revised `--jt` backend and the reviewed `--jt-packed` decoder. See the [JT comparison](../../../results/jt-replay.md) for the general backend and the opt-in fixed-block specialization, including cold-cache replays.

[RTEMS port](../README.md) · [Jx experiments](study/README.md) · [Measured data](results.json) · [Shared C source](codec.c) · [Self-hosted compiler](../selfhost/README.md)

**[Updated results with four optimizations](tuned.md)** · Optimizing IR960 now uses 41.15% fewer compression instructions and 48.43% fewer decompression instructions than unrolled GCC -O3 on this workload. The original comparison below remains reproducible.

The [standalone JT mode](../../../results/jt.md#gzip) uses the original module without the codec-specific passes. Run `ports/rtems/gzip/run.sh "$out" --jt` after the original self-host build. It checks [the JT measurements](jt.json) in a separate `gzip-jt` build directory.

## Original baseline

GCC 3.3.6 patched3 with `-O3 -funroll-loops` used the fewest instructions on this workload. Optimizing IR960 used **6.35% more instructions to compress**, **12.07% more to decompress** and **20.52% more code bytes** than that build. Compared with the previous RTEMS benchmark's GCC setting of `-O2 -funroll-loops`, optimizing IR960 used 39.9% fewer compression instructions and 28.0% fewer decompression instructions.

## Scope

All builds compile the same 14 functions in a freestanding gzip codec written for the common C subset. The encoder uses greedy LZ77 matching with one candidate per hash bucket and one final fixed-Huffman DEFLATE block. It writes the gzip header, CRC-32 and original size. The decoder accepts that limited format. Use only bounded test inputs. GNU gzip's command line, dynamic Huffman blocks, file I/O and zlib compression levels are outside this comparison.

Each build processes four independent 4 KiB members in the same RTEMS 4.6.6 worker. Counts are sums across the four inputs. Each timed call includes its own CRC table setup. Code size covers all exported codec routines, including standalone copies of inlined helpers and any object alignment. The runtime compiler itself, harness, data, RTEMS boot and compilation work are excluded.

| Build | Compression instructions | Decompression instructions | Combined | Code bytes |
|---|---:|---:|---:|---:|
| GCC -O2 | 2,082,080 | 1,512,006 | 3,594,086 | 2,656 |
| GCC -O2 -funroll-loops | 2,031,408 | 1,463,920 | 3,495,328 | 3,472 |
| GCC -O3 | 1,185,668 | 981,745 | 2,167,413 | 6,496 |
| GCC -O3 -funroll-loops | 1,148,005 | 940,226 | 2,088,231 | 7,328 |
| Optimizing IR960 | 1,220,861 | 1,053,726 | 2,274,587 | 8,832 |
| IR960 C subset running under RTEMS | 6,690,689 | 5,603,979 | 12,294,668 | 8,392 |

The [optimizing build](lower.py) uses the patched FTLC exporter at -O2 and IR960's extended module backend. The module driver checks [reviewed SSA digests](reviewed.json), splits merged constant stores and lowers bitwise complement. The reviewed module path supports variable logical shifts. This build opts into two additional local registers when no symbol addresses, wide operations or indirect calls need those registers. The [resident C compiler](../selfhost/README.md) compiles the same source inside the worker using its simpler stack-based emitter.

## Per-input results

Numbers in pairs are compression / decompression instructions. GCC here uses -O3 with loop unrolling. All six builds produced identical bytes for each input. The four gzip members together occupied 7,494 bytes from 16,384 input bytes.

| Input | Gzip bytes | GCC | Optimizing IR960 |
|---|---:|---:|---:|
| Repeated text | 80 | 161,076 / 155,352 | 169,206 / 163,036 |
| Compiler C source | 1,784 | 282,669 / 241,972 | 300,153 / 260,640 |
| i960 compiler executable | 1,293 | 250,960 / 219,899 | 265,322 / 232,128 |
| Deterministic noise | 4,337 | 453,300 / 323,003 | 486,180 / 397,922 |

The noise case accounts for 74,919 of the 113,500 extra decompression instructions. It is the first place to profile the literal decoding path. A fixed-Huffman block can expand incompressible data.

## Reproduce offline

Use the [self-hosting build](../selfhost/README.md#reproduce-offline) and the same base output directory. With both local Docker images, the RTEMS exporter, system `gzip` and Python with zlib available, run from the IR960 root.

```sh
ports/rtems/gzip/run.sh "$out"
```

The [runner](run.sh) uses the existing compiler binary and tuned kernel archive, with container networking disabled. The [worker](worker.c) compares recovered bytes, checks guards and completes the normal tick-five wake. The [measurement script](record.py) runs the stock AcceleRAID 160 emulator and a private trace build. It counts one dispatch per instruction within each linked or generated codec range and checks one uninterrupted entry per call. It reads back the compressed data and verifies every member with system gzip and Python zlib. The emulator results do not predict physical throughput or hardware cycles.

Inspect `$out/gzip` for the six-build image, linker map, FTLC IR, assembly, individual gzip members and JSON measurements. The runner compares the new measurements to the checked-in receipt.
