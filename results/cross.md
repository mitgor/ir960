# Six more IR960 optimizations for Doom

[All studies](../docs/improvements.md#all-studies-in-order) · [Previous · six](six.md) · [Next · pairs](pairs.md) · [Raw data](cross.json)

On the 2,000-frame replay, the new IR960 build used **245,232 instructions per frame**, down **7.74%** from [previous IR960](six.md) and **37.03%** from optimized GCC. On the 640-frame route it used **378,663**, down **6.44%** and **29.93%**, respectively. All six groups used fewer instructions than both controls on both routes.

## Emulator FPS

These are measured host frames per second on 2026-12-27. The table shows medians and the full range of six trials per build and route.

| Build | 2,000 frames, FPS | 640 frames, FPS | Long route instructions/frame | Short route instructions/frame |
|---|---:|---:|---:|---:|
| New IR960 | 111.43 (75.18–141.68) | 66.30 (51.03–87.22) | 245,232.12 | 378,662.60 |
| Previous IR960 | 108.22 (84.83–120.44) | 70.24 (40.97–80.32) | 265,800.08 | 404,717.70 |
| Optimized GCC | 79.33 (69.52–99.97) | 58.85 (50.25–66.95) | 389,425.70 | 540,385.22 |

| New IR960 compared with | Long route FPS change | Short route FPS change | Rounds faster on 2,000 | Rounds faster on 640 |
|---|---:|---:|---:|---:|
| Previous IR960 | +2.96% | −5.61% | 4/6 | 4/6 |
| Optimized GCC | +40.45% | +12.65% | 6/6 | 5/6 |

Each [round](../experiments/cross/study.sh) used a different order of the three builds, covering all six permutations. Every trial started a fresh PyPy process. A monotonic timer covered 1,992 or 632 frames after eight warm-up frames, including frame hashing and host callbacks. The [raw report](cross.json) retains all 36 elapsed times and FPS samples. Changes use unrounded medians.

New IR960 had higher median FPS than optimized GCC on both routes. The comparison with previous IR960 was mixed. On the 640-frame route, new IR960 won four of six rounds but had a lower overall median. The medians rank each build’s six samples independently, while round wins compare the two samples from the same round. The wide, overlapping ranges leave the FPS change against previous IR960 uncertain. Instruction counts repeated exactly.

The offline v20 engine has the same 28 game functions and two newlib routines selected in every build. The rest stays at GCC. The optimized GCC control uses patched GCC 3.3.6 with `-O2 -funroll-loops` and the same newlib byte loops as the previous study. Both controls reproduced the previous study's object files byte for byte. All three builds were timed afresh.

## Which changes mattered

The six groups saved **40,971,385 instructions** on the long route and **16,466,825** on the shorter one. Automap walls contributed the most on the long route, while spans contributed the most on the shorter route. The table gives instructions saved relative to previous IR960 and the reduction as a share of each group's previous work.

| Group | Saved on 2,000 | Reduction | Saved on 640 | Reduction |
|---|---:|---:|---:|---:|
| Automap walls | 16,001,876 | 46.97% | 2,826,772 | 47.14% |
| Spans | 7,442,979 | 10.12% | 5,324,296 | 10.16% |
| Columns | 6,282,018 | 4.89% | 4,070,227 | 5.53% |
| Fixed multiplication and callers | 5,796,967 | 6.63% | 2,487,136 | 5.80% |
| Patch drawing | 3,521,888 | 17.24% | 1,045,336 | 16.84% |
| Memory copies | 1,925,657 | 9.84% | 713,058 | 10.98% |

The [profiler](../experiments/ten/profile.py) attributes instructions to their executing function. The [audit](../experiments/cross/record.py) groups inlined functions with their callers so moving work between them earns no credit. Outside these 13 symbols, entry and instruction counts were identical between the IR960 builds. The group savings sum exactly to the whole-engine difference. FPS measures all six changes together.

## What changed in IR960

The [late passes](../experiments/cross/lower.py) rewrite 11 generated functions. They require [exact assembly digests](../experiments/cross/reviewed.json) for all 13 inputs. The general CLI, game C sources, emulator and production firmware are unchanged.

- **Automap** keeps the line pointer, count and cheat flag in registers in `AM_drawWalls`. It writes endpoint coordinates for visible walls and preserves the final static coordinates even for a hidden last wall. This relies on the reviewed renderer leaving the line array, count and cheat flag unchanged.
- **Spans** use `modify` to combine texture coordinate bits in `doom_span`. The specialized copy in `R_DrawSpanLow` omits detail selection and keeps the alignment and tail paths.
- **Columns** pass eight fields in registers directly to the body of `doom_column_c` inside `R_DrawColumnLow`. The wrapper keeps its bounds checks and the kernel retains the wrapping and clamping paths.
- **Fixed multiplication** inlines `FixedMul` at 23 sites in `R_MapPlane`, `AM_clipMline`, `R_PointOnSide`, `R_RenderSegLoop` and `R_StoreWallRange`. When the next shift discards the low half, only the required signed bits are assembled. On the long route, calls to `FixedMul` fell from 2,636,155 to 379,284. Together with 314,094 removed column calls, this explains all 2,570,965 eliminated calls. The span wrapper previously used a tail jump.
- **Patches** copy vertical pixel runs in groups of eight with four-, two- and one-pixel tails. `V_DrawPatch` advances from the end of each run to the next header without reloading the length. The patch and framebuffer occupy separate memory.
- **Memory copies** use 16-, eight- or four-byte transfers in `doom_nl_memcpy` when both pointers and the remaining length allow it. Byte loops handle unaligned copies and tails. This assumes disjoint ordinary memory.

## Validation and costs

Every build matched all 3,320 reference frame hashes across the 168-, 512-, 640- and 2,000-frame scripts. The 168-frame script does not exercise automap walls. Frame sequences and instruction profiles repeated exactly. The [linked tests](../experiments/cross/direct.py) passed 20,065 checks per build, including 10,240 copy cases, patch lengths 0 through 200, wrapped column coordinates, and automap colors and visibility. The new copy trace checks alignment and exact byte coverage. Another [13,468 kernel checks](../experiments/engine/check.py) passed per build. Hooks used to isolate dependencies in direct tests ran only on private copies.

Executable code grew from 388,128 to **390,640 bytes**. GCC used 389,632 bytes. Original weak bodies remain linked. On the long route, modeled instruction-cache misses rose from 2,880,793 to 2,938,204 (+1.99%) while modeled data-read misses fell from 47,836,087 to 37,890,015 (−20.79%). The emulator counts a multiword memory operation as one instruction. Hardware timing, memory stalls and FPS on the 80960RS remain unmeasured.

## Reproduce offline

Run `./run.sh --cross` in the IR960 repository with the [local toolchain and inputs](top10.md#verification-and-reproduction). Docker runs with networking and pulling disabled. The printed build directory contains a `cross` subdirectory with generated assembly, linked binaries, maps, logs, per-trial profiles and `cross.json`. The [previous study](six.json) supplies the reference hashes and counters.
