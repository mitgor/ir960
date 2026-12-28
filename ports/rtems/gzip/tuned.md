# Tuned gzip on i960 RTEMS

[Original study](README.md) · [Previous measurements](results.json) · [Tuned measurements](tuned.json) · [RTEMS port](../README.md)

Optimizing IR960 used **41.15% fewer instructions to compress** and **48.43% fewer to decompress** than patched3 GCC 3.3.6 at `-O3 -funroll-loops`. It won both comparisons on every input. Its linked codec was 23.14% smaller, including 1,600 bytes of lookup tables.

## Emulator results

Counts sum four independent 4 KiB members. Each call includes the gzip wrapper, CRC table construction and CRC computation. Code size covers all 14 codec functions, padding and any embedded tables. Boot, compilation, the compiler executable, harness and working buffers are excluded. Guest instruction counts measure work in the emulator. Hardware execution time depends on memory behavior and other costs.

| Compiler | Compression | Decompression | Combined | Codec bytes |
|---|---:|---:|---:|---:|
| GCC -O2 | 2,082,080 | 1,512,006 | 3,594,086 | 2,656 |
| GCC -O2 -funroll-loops | 2,031,408 | 1,463,920 | 3,495,328 | 3,472 |
| GCC -O3 | 1,185,668 | 981,745 | 2,167,413 | 6,496 |
| GCC -O3 -funroll-loops | 1,148,005 | 940,226 | 2,088,231 | 7,328 |
| Previous optimizing IR960 | 1,220,861 | 1,053,726 | 2,274,587 | 8,832 |
| **Tuned optimizing IR960** | **675,616** | **484,867** | **1,160,483** | **5,632** |
| Previous RTEMS-resident IR960 | 6,690,689 | 5,603,979 | 12,294,668 | 8,392 |
| RTEMS-resident IR960 with register allocation | 4,097,410 | 3,430,292 | 7,527,702 | 5,524 |

Compared with its previous version, optimizing IR960 cut compression by 44.66%, decompression by 53.99% and size by 36.23%. The resident C subset cut those measures by 38.76%, 38.79% and 34.18% respectively. The resident compiler still generates slower code than all four GCC configurations on this benchmark.

### Individual members

Each instruction pair gives compression / decompression. GCC here uses unrolled -O3.

| Input | Gzip bytes | GCC | Previous optimizing IR960 | Tuned optimizing IR960 |
|---|---:|---:|---:|---:|
| Repeated text | 80 | 161,076 / 155,352 | 169,206 / 163,036 | 88,400 / 76,698 |
| Compiler C source | 1,784 | 282,669 / 241,972 | 300,153 / 260,640 | 176,978 / 134,785 |
| i960 compiler executable | 1,293 | 250,960 / 219,899 | 265,322 / 232,128 | 156,444 / 123,716 |
| Deterministic noise | 4,337 | 453,300 / 323,003 | 486,180 / 397,922 | 253,794 / 149,668 |

## Four changes

The first three are [specializations](tune.py) for the [reviewed FTLC definitions](reviewed.json). The fourth runs inside the separate native compiler.

1. **Fixed-Huffman symbols.** The compiler computes a 288-entry encoding table and a 512-entry decoding table. Each halfword packs a code or symbol with its bit count. The decoder uses the same nine-bit lookahead as the C source. The reserved symbols still reach the original error check.
2. **Control inlining.** Compile the two entry points with external declarations for their helpers. The wrappers share the existing CRC and block routines, while the inner loops retain local inlining. The original and separately exported wrapper bodies are checked by digest.
3. **Packed byte operations.** Match single-use word extraction sequences and emit indexed byte loads for hashing, comparisons, back references and CRC. Write unpacked bytes directly, clearing the upper lanes on the first write to each word. Overlapping copies still proceed one byte at a time.
4. **Native register allocation.** The [self-hosted compiler](../selfhost/README.md#register-allocation) assigns frequently accessed stack slots to local i960 registers, folds redundant moves and relocates branches and calls.

The inputs also guided tuning. These results apply to the bounded [fixed-Huffman codec](codec.c) with one final DEFLATE block. They do not establish performance for GNU gzip, dynamic trees or arbitrary C programs. GCC and both IR960 paths use identical C source. Only the optimizing IR960 path receives the codec-specific transformations.

## Reproduce offline

Use the output directory from the [nine-function kernel run](../nine/README.md#verification-and-reproduction). Run from the repository root with the [local prerequisites](README.md#reproduce-offline).

```sh
ports/rtems/selfhost/run.sh "$out"
ports/rtems/selfhost/run.sh "$out" --registers
ports/rtems/gzip/run.sh "$out"
ports/rtems/gzip/run.sh "$out" --tuned
```

The previous study uses `$out/gzip` and the tuned study uses `$out/gzip-opt`. Each image contains all four GCC controls and two IR960 variants. Both use the previous compiler binary for the input sample, even when the new compiler runs in RTEMS. The [recorder](record.py) checks matching input hashes, compressed stream hashes, source hash and all GCC measurements. Every build produced the same 7,494 bytes from 16,384 input bytes. System gzip and Python zlib independently decoded each member.

The [additional checks](boundaries.py) run the same tuned object in the functional interpreter. They cover 47 round trips from zero to 4,096 bytes, an external fixed block, padding, preserved registers and 48 corrupted CRCs. Only the stock and instrumented AcceleRAID board emulator runs supply the RTEMS benchmark results.
