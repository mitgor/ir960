# Median cost of complete Doom frames

[All studies](../docs/improvements.md#all-studies-in-order) · [Previous · frames](frames.md) · [Next · fast](fast.md) · [Raw data](median.json)

The new IR960 build brought the median complete 3D frame below 400,000 guest instructions on both emulator routes. The long route cleared the target by **2,204.5** instructions and the short route by **7,943**.

The long script runs for 2,000 frames and the short one for 640. We exclude the first eight frames and select every remaining frame that called `R_RenderPlayerView`. That gives exactly 750 long-route and 413 short-route views for each build. The complete frame includes game logic, the 3D view, masked walls and sprites, HUD and presentation. Host timing includes frame hashing. Automap frames are excluded.

## Complete 3D frames

Instruction columns report guest instructions per frame. FPS shows the median and range of six emulator trials.

| Route | Build | Median | Mean | Below 400k | Peak | Complete FPS |
|---|---|---:|---:|---:|---:|---:|
| 2,000 | New IR960 | 397,795.5 | 351,945.68 | 380/750 | 646,509 | 91.80 (91.45–92.43) |
| 2,000 | Previous IR960 | 424,702.5 | 369,109.85 | 359/750 | 671,934 | 86.04 (85.87–86.42) |
| 2,000 | Optimized GCC | 692,174.5 | 646,208.00 | 180/750 | 1,102,123 | 59.06 (58.89–59.25) |
| 640 | New IR960 | 392,057 | 377,099.17 | 226/413 | 625,477 | 80.70 (80.33–81.35) |
| 640 | Previous IR960 | 411,260 | 396,861.83 | 200/413 | 669,505 | 75.50 (74.95–75.78) |
| 640 | Optimized GCC | 701,602 | 697,543.99 | 0/413 | 1,043,091 | 53.32 (53.20–53.43) |

| Route | New IR960 compared with | Fewer median instructions | Median FPS change | Faster rounds |
|---|---|---:|---:|---:|
| 2,000 | Previous IR960 | 6.34% | +6.70% | 6/6 |
| 2,000 | Optimized GCC | 42.53% | +55.43% | 6/6 |
| 640 | Previous IR960 | 4.67% | +6.89% | 6/6 |
| 640 | Optimized GCC | 44.12% | +51.35% | 6/6 |

Compared with [previous IR960](frames.md), 21 more long-route frames and 26 more short-route frames dropped below 400,000 instructions. None moved back above the threshold. On the long route 703 frames improved and 47 cost up to six extra instructions. All 413 short-route frames improved.

### Complete-frame FPS by round

| Round | Long new | Long previous | Long GCC | Short new | Short previous | Short GCC |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 92.43 | 86.42 | 59.25 | 81.35 | 75.78 | 53.26 |
| 2 | 92.23 | 86.04 | 59.17 | 80.87 | 75.53 | 53.36 |
| 3 | 91.59 | 85.87 | 59.05 | 80.98 | 75.46 | 53.43 |
| 4 | 91.61 | 85.89 | 59.08 | 80.33 | 75.59 | 53.20 |
| 5 | 91.45 | 86.29 | 58.89 | 80.52 | 75.45 | 53.28 |
| 6 | 91.99 | 86.03 | 58.94 | 80.40 | 74.95 | 53.36 |

The [trial order](../experiments/views/time.sh) covers every permutation of the three builds. Each route runs in a fresh PyPy process. Within a trial, FPS divides the selected frame count by total measured time for those frames. Host scheduling, interpreter work and JIT compilation affect the result. Physical 80960RS speed remains unmeasured.

## Renderer only

The [renderer timer](../experiments/views/profile.py) starts at `R_RenderPlayerView` and ends at the first `NetUpdate` after the masked pass. These figures use the same selected frames.

| Route | Build | Median | Mean | Renderer FPS |
|---|---|---:|---:|---:|
| 2,000 | New IR960 | 360,381.0 | 312,934.88 | 107.48 (107.04–108.25) |
| 2,000 | Previous IR960 | 386,595.0 | 330,099.05 | 99.24 (99.07–99.76) |
| 2,000 | Optimized GCC | 626,699.5 | 581,780.26 | 68.57 (68.31–68.85) |
| 640 | New IR960 | 352,311 | 333,289.06 | 96.02 (95.55–96.77) |
| 640 | Previous IR960 | 371,033 | 353,051.71 | 88.45 (87.77–88.77) |
| 640 | Optimized GCC | 627,692 | 627,845.95 | 62.35 (62.21–62.45) |

### Where the instructions went

Mean guest instructions saved per view relative to previous IR960, from matched phase counters.

| Route | BSP and walls | Planes | Masked pass | Total |
|---|---:|---:|---:|---:|
| 2,000 | 2,636.0 | 14,400.4 | 127.7 | 17,164.2 |
| 640 | 2,771.0 | 16,748.9 | 242.7 | 19,762.7 |

### Modeled renderer cache misses per view

| Route | Build | Instruction misses | Data read misses |
|---|---|---:|---:|
| 2,000 | New IR960 | 1,499.2 | 22,043.6 |
| 2,000 | Previous IR960 | 2,248.0 | 23,145.9 |
| 2,000 | Optimized GCC | 2,017.1 | 24,026.0 |
| 640 | New IR960 | 1,551.4 | 24,027.5 |
| 640 | Previous IR960 | 2,264.7 | 25,072.5 |
| 640 | Optimized GCC | 1,986.6 | 27,377.7 |

## Six changes

The [IR960 late passes](../experiments/median/lower.py) check the [reviewed schedules](../experiments/median/reviewed.json) before changing six assembly units. They target the pinned low-detail v20 engine.

1. Fuse the `R_MakeSpans` edge walk into the flat-plane loop in `R_DrawPlanes`. Keep the original open and close order and skip unchanged edge pairs.
2. Keep the view origin, height, flat source and lighting table in registers across the plane. Pass row arguments directly and skip writes to intermediate `ds_*` scratch variables that the private span path never reads.
3. Remove three sign repairs from fixed-point products with nonnegative operands. The height check excludes the minimum signed integer and the pinned projection uses positive slope and distance scales. Preserve the other signed corrections, rounding and row caches.
4. Calculate the paired palette address bias once per plane and enter the packed span loop with its lighting address ready.
5. Inline mapped and resident lump hits in `R_GetColumn`. Retain the zone tag update and the original miss and diagnostic paths.
6. Send opaque wall columns directly to the paired loop using the source returned by `R_GetColumn`. Check the viewport and palette during frame setup. Keep the generic callback for other layouts and the existing handling for empty intervals and special lighting.

The private paths assume the pinned engine’s valid clipped edges, contiguous low-detail pixel pairs, initialized lighting tables and stable callbacks during rendering. Standalone drawing routines retain their original interfaces. The private plane path leaves intermediate span globals unspecified after drawing. The pinned engine overwrites them before use. Fixed lighting, unsupported plane layouts and cold palettes still take the original plane path.

The linked executable grew by 1,248 bytes to 400,048. A four-byte wall palette pointer fits within the existing BSS alignment, leaving BSS at 550,432 bytes. The earlier opaque cache recorded the same 98 and 64 hits including warm-up. No additional frame buffer was allocated.

## Verification and reproduction

Run `./run.sh --median` using the [offline prerequisites](top10.md#verification-and-reproduction). The printed build directory contains a `median` subdirectory with separate binaries, maps, logs and per-frame counters. The [JSON report](median.json) retains all trial times and the complete guest instruction series aligned to each route’s `view_frames`.

- The link keeps the same 28 game functions and two newlib routines. Both controls reproduced the binaries in the [previous report](frames.json) from `82b4564` byte for byte. GCC uses patched3 GCC 3.3.6 with `-O2 -funroll-loops`.
- Each build matched all 3,320 reference frames across four scripts and passed 13,468 kernel checks and 30,740 shared linked checks. The new build also passed 37 opaque-cache and 135 tall-post checks.
- [Additional probes](../experiments/median/probes.py) compared 64 plane and 180 column cases with previous IR960 and tested 16 texture cache combinations. The plane cases check guard bytes, row caches and span start indices. A [regression test](../tests/test_median.py) checks that wall setup preserves the registers carrying opaque-cache state.
- The [audit](../experiments/median/record.py) checks input identities, link order, reference frame hashes, view numbers, cache hits and repeated instruction counters. The six repetitions produced identical guest counts within each build and route.
