# Six low-detail Doom optimizations on the i960 emulator

[All studies](../docs/improvements.md#all-studies-in-order) · [Previous · cross](cross.md) · [Next · views](views.md) · [Raw data](pairs.json)

The combined build averaged **198,720 i960 instructions per frame** on the 2,000-frame replay, down **18.97%** from [previous IR960](cross.md) and **48.97%** from optimized GCC. The compiler changes alone reached **216,698**, an 11.64% reduction from previous IR960. Caching automap wall pixels saved a further **17,978** per frame on average.

The 640-frame route averaged **329,212** with all six changes. It spends more time drawing 3D views. Its reductions were **13.06%** against previous IR960 and **39.08%** against GCC.

## Measured emulator throughput

Each FPS cell shows the median and full range of six trials on 2026-12-27. The compiler-only build ran once per route to isolate instruction counts.

| Build | Long route FPS | 640-frame FPS | Long instructions/frame | 640 instructions/frame |
|---|---:|---:|---:|---:|
| New IR960 + automap cache | 165.37 (164.38–165.94) | 94.82 (94.35–95.50) | 198,720.33 | 329,211.82 |
| New IR960 compiler only | Profile only | Profile only | 216,698.28 | 336,672.15 |
| Previous IR960 | 142.02 (141.88–142.69) | 87.32 (87.17–87.75) | 245,232.12 | 378,662.60 |
| Optimized GCC | 99.48 (99.16–100.54) | 67.71 (67.07–67.98) | 389,425.70 | 540,385.22 |

| Combined build compared with | Long FPS change | 640 FPS change | Faster rounds on long route | Faster rounds on 640 |
|---|---:|---:|---:|---:|
| Previous IR960 | +16.44% | +8.59% | 6/6 | 6/6 |
| Optimized GCC | +66.23% | +40.04% | 6/6 | 6/6 |

The [run order](../experiments/pairs/study.sh) covers every permutation of the three timed builds. Each trial starts a fresh PyPy process. A monotonic timer covers 1,992 or 632 frames after eight warm-up frames, including frame hashing and callbacks. Startup and linking are excluded. Percentages use unrounded medians. The [raw report](pairs.json) retains all 36 elapsed times and FPS samples. Host scheduling and interpreter costs affect these numbers. Card FPS remains unmeasured.

## How much of the replay was 3D?

Separate [coverage runs](../experiments/pairs/paths.py) read the guest instruction counters at frame boundaries after timing finished. Each frame entered either the 3D view renderer or the automap. The table counts the entire frame, including game logic and presentation, for each set of frame numbers.

| Route | Mode | Frames | GCC instructions/frame | Prior IR960 | Compiler only | Combined |
|---|---|---:|---:|---:|---:|---:|
| 2,000 | 3D view | 750 | 646,208 | 487,807 | 421,773 | 421,773 |
| 2,000 | Automap | 1,242 | 234,364 | 98,750 | 92,861 | 64,027 |
| 640 | 3D view | 413 | 697,544 | 522,360 | 461,227 | 461,227 |
| 640 | Automap | 219 | 244,008 | 107,671 | 101,782 | 80,252 |

The wall cache served 1,074 of 1,242 map frames on the long replay and 151 of 219 on the shorter one. The compiler-only and combined builds spent identical instruction totals on 3D frames. The **200,000 target applies to the average across the replay**. On the long route, 1,365 of 1,992 measured frames came in under that number. The most expensive frame took 755,632 instructions.

## Where the savings came from

The [audit](../experiments/pairs/record.py) includes the internal copy labels and combines inlined work with its callers. These are instructions saved per frame relative to the prior IR960 build. The three column changes share one loop, so their measured effect is reported together.

| Group | Long route | 640 frames |
|---|---:|---:|
| Low-detail columns | 17,618.98 | 24,955.54 |
| Plane mapping and spans | 4,902.46 | 10,955.52 |
| Memory copies | 6,012.39 | 6,079.39 |
| Automap walls, clipping and lines | 17,977.95 | 7,460.33 |

1. **Paired pixels.** The [late compiler passes](../experiments/pairs/lower.py) expand the 32 standard immutable color tables to duplicated byte pairs once on the guest. Adjacent aligned column destinations use one halfword store. Nonstandard tables and unsuitable destinations retain the previous paths.
2. **Texture reuse.** For small positive steps, compute how many rows stay on the same wrapping texel and reuse its color for up to 12 rows. A division counts as one guest instruction. Its latency on the processor could change the tradeoff.
3. **Column bounds.** A positive-length post can omit pixel-by-pixel clamps when both endpoints and the intervening fixed-point arithmetic are in range. Other cases retain the scalar checks.
4. **Packed spans.** The low-detail tail in `R_MapPlane` passes packed coordinates directly to the inner loop of `R_DrawSpanLow`. Other callbacks retain the original dispatch. The loop writes a pair at every even destination and enters its unrolled body at the required remainder.
5. **Memory copies.** Jointly even addresses permit halfword transfers. Common 12- and 39-byte lengths get straight-line copies when alignment allows. The byte loop remains available for other pointers.
6. **Automap cache.** The [engine-specific optimization](../experiments/pairs/walls.py) records ordered wall pixel offsets and colors. Each frame still clears the map and processes the grid, player, marks and other overlays. Reuse requires the same level identity, geometry bindings, transform, light and player visibility settings, plus exact comparisons of line flags, specials and sector heights. Level geometry is assumed immutable within the reviewed v20 level. Above 2,048 lines or 512 sectors the cache is bypassed. A log reaching 4,096 pixels is discarded.

## Verification and costs

- All four builds matched all 3,320 reference frame hashes across the 168-, 512-, 640- and 2,000-frame scripts. Instruction counts and frame sequences repeated exactly. The coverage runs reproduced the measured image hashes, frame sequences and counters.
- Each build passed 13,468 [kernel checks](../experiments/engine/check.py) and 30,634 [linked checks](../experiments/pairs/direct.py). The latter include 12,544 combinations of copy length and alignment, wrapped and clamped columns, all span remainders, cache invalidation and overflow. Development tests exposed an incorrect shift on posts and a byte-copy loop that rechecked alignment using a data byte. Both fixes are included.
- The combined build added **4,160 executable bytes** and **61,540 bytes of BSS** relative to previous IR960. Modeled instruction-cache misses rose **38.90%** on the long route and **43.51%** on the shorter route. Modeled data-read misses changed by +0.09% and −0.13%, respectively. The 80960RS needs separate validation for timing, memory layout and alignment.
- The baseline is the v20 engine with 28 game functions and two newlib routines selected for replacement. The rest stays at GCC. Both controls reproduced the [previous study's](cross.json) binaries byte for byte. GCC 3.3.6 patched3 used `-O2 -funroll-loops`. The GCC control has the original automap implementation. The combined comparison includes that algorithmic change.

## Reproduce offline

Use `./run.sh --pairs` with the [local toolchain and inputs](top10.md#verification-and-reproduction). Docker networking and pulls are disabled. The `pairs` subdirectory of the printed build directory contains the assembly, maps, ELF images, individual profiles, coverage logs and `pairs.json`. These opt-in passes require [exact input schedules](../experiments/pairs/reviewed.json). The general CLI, Doom sources, interpreter and production firmware are unchanged.
