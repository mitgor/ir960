# Six hot functions on the i960 emulator

[All studies](../docs/improvements.md#all-studies-in-order) · [Previous · four](four.md) · [Next · cross](cross.md) · [Raw data](six.json)

On 2026-12-27 the tuned build used **31.75% fewer i960 instructions per frame** than optimized GCC on the 2,000-frame replay and **25.11% fewer** on the 640-frame replay. Against [the previous IR960 build](four.md), the reductions were **24.02% and 18.37%**. Each of the six functions beat both controls on all four scripts.

## Measured emulator throughput

The v20 Doom engine uses 28 game functions and two newlib routines as substitutions. The rest of the engine stays at GCC in every build. The second row isolates the effect of using GCC for the six selected functions with the other 24 held at IR960. The third row measures IR960 before this round of tuning.

| Build | Long instructions/frame | 640 instructions/frame | Long host FPS | 640 host FPS |
|---|---:|---:|---:|---:|
| GCC for all 30 | 389,425.70 | 540,385.22 | 84.88 (46.07–99.63) | 57.49 (29.49–65.14) |
| GCC for six, IR960 for 24 | 372,813.08 | 520,288.80 | 79.62 (76.73–88.95) | 54.18 (43.41–59.83) |
| Previous IR960 | 349,840.24 | 495,808.75 | 84.14 (28.14–101.46) | 49.30 (30.81–62.70) |
| Tuned IR960 | 265,800.08 | 404,717.70 | 111.03 (69.75–125.73) | 67.66 (53.61–80.69) |

The changes in median FPS on the long and 640-frame routes were **+30.80% and +17.69%** against GCC for all 30, **+39.45% and +24.87%** against GCC for six, and **+31.95% and +37.24%** against previous IR960. The same previous IR960 binary ran at both 101.46 and 28.14 FPS on the long replay. The spread makes the precise speedup uncertain even though the instruction counts repeated exactly.

Each cell gives the median FPS and full range of four fresh PyPy processes. The [run order](../experiments/six/study.sh) places each build in each position once and balances which build runs immediately before it within a round. A monotonic timer covers the final 1,992 or 632 frames after eight warm-up frames. Timing includes frame hashing and host callbacks. Startup, linking and initialization are excluded.

The host was busy and throughput varied. Compare these contemporaneous trials within each route. The [raw report](six.json) includes every timed sample. The emulator counts a multiword memory operation as one instruction. Hardware costs for memory traffic, taken branches and stalls require separate measurements on the 80960RS.

## Where the savings came from

The six functions made up 61.33% of the previous long replay. Their combined instruction count fell 45.05% on the long replay and 33.18% on the 640-frame replay compared with the same six GCC bodies. Holding the other 24 substitutions fixed, that saved 28.70% and 22.21% of whole-frame instructions.

These counts exclude callees and warm-up. Each percentage compares tuned IR960 with optimized GCC.

| Function | Long GCC | Long prior | Long tuned | Change | 640 GCC | 640 prior | 640 tuned | Change |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `doom_column_c` | 138,782,390 | 137,926,503 | 115,907,898 | −16.48% | 77,743,689 | 80,112,937 | 65,490,002 | −15.76% |
| `doom_nl_memset` | 126,984,033 | 99,768,798 | 9,547,293 | −92.48% | 25,104,738 | 19,723,298 | 2,252,577 | −91.03% |
| `doom_span` | 84,928,149 | 77,984,054 | 64,877,020 | −23.61% | 61,858,427 | 55,980,593 | 46,680,444 | −24.54% |
| `doom_screen_copy` | 41,457,504 | 47,821,944 | 19,939,920 | −51.90% | 13,153,184 | 15,172,424 | 6,326,320 | −51.90% |
| `R_RenderSegLoop` | 36,191,688 | 34,897,484 | 30,602,838 | −15.44% | 20,368,003 | 19,495,114 | 17,061,406 | −16.23% |
| `FixedMul` | 44,814,635 | 28,997,705 | 19,113,525 | −57.35% | 21,895,184 | 14,167,472 | 9,271,546 | −57.65% |

Memory fills accounted for **53.89% of the improvement over the previous IR960 build** on the long replay and **30.35%** on the shorter one. The benchmark preserves the [same byte-loop newlib input](../experiments/engine/units.py) for both compilers. GCC 3.3.6 patched3 compiles it with `-O2 -funroll-loops -ffreestanding -fno-builtin`. A separately hand-optimized C library would be a different baseline.

## Compiler changes

The [six passes](../experiments/six/lower.py) operate on freshly generated i960 assembly after register allocation. Each [input digest](../experiments/six/reviewed.json) pins the exact register assignments and control flow. They run only under `--six`. The original game sources, general compiler CLI, emulator and production firmware are unchanged.

- **Columns** keep the wrapping texture coordinate and step shifted left nine bits. A logical shift right by 25 extracts the seven index bits, saving a mask per sample. Clamped columns update the index in place.
- **Memory fills** write a byte prefix until the destination is 16-byte aligned. Four quadword stores cover 64 bytes. Smaller stores handle the remainder without crossing the end of the buffer.
- **Spans** check low-detail alignment once and process four pairs of samples per loop. The original pair and single-sample paths handle tails, preserving lookup and store order.
- **Screen copies** move 128 bytes per iteration. They use 16-byte transfers for aligned buffers, eight-byte transfers when both pointers allow them, and the original word and byte fallbacks otherwise. The source and destination are disjoint and the size is exactly 64,000 bytes.
- **Wall rendering** keeps the column, stop position and three interpolation steps in local registers across the reviewed callbacks. The column remains visible to callees through the original global stores. Plane writes reuse the plane pointer.
- **Fixed multiplication** uses sign-bit branches to correct the high half of the unsigned product only for negative inputs. This preserves the signed 16.16 result.

## Correctness and tradeoffs

- Every build matched all 3,320 reference frame hashes across the 168-, 512-, 640- and 2,000-frame scripts, including warm-up. Repeated trials had identical instruction counts and frame sequences.
- The [direct checks](../experiments/six/direct.py) add 512 wall cases, 1,351 renderer and engine cases, 2,320 fills and 16 full-screen copies to the [13,468 existing cases](../experiments/engine/check.py) per build. The tuned memory trace checks alignment and exact byte coverage. A development replay exposed stale indices in the wall plane writes. A [regression test](../tests/test_six.py) now checks the byte and halfword indices.
- The [linker](../experiments/six/link.sh) rebuilds the same 30 definitions in the same order. The [audit](../experiments/six/record.py) verifies the previous IR960 and cumulative GCC executable sections against the earlier binaries. It checks the thinker pointer, matched function entries and every other symbol's instruction count for the two comparisons that change only six functions.
- The tuned image contains 388,128 executable bytes, up 800 from previous IR960 and down 1,504 from the cumulative GCC control. Weak copies of original functions remain. Modeled data read misses fell from 55,724,974 to 47,836,087 on the long route and from 21,688,362 to 19,142,422 on the 640-frame route relative to previous IR960.

## Reproduce offline

Use `./run.sh --six` with the [local toolchain and inputs](top10.md#verification-and-reproduction). Docker runs with networking and pulling disabled. The `six` subdirectory of the printed build directory contains the assembly, ELF images, maps, logs and `six.json`. The interpreter uses the same pinned Freedoom WAD, key scripts and profiler as the prior comparison.
