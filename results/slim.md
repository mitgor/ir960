# Smaller IR960 caches and complete Doom frames

[All studies](../docs/improvements.md#all-studies-in-order) · [Previous · lean](lean.md) · [Next · swift](swift.md) · [Raw data](slim.json)

**The median remains above 325,000 guest instructions on both routes.** The new build reached 339,483 on the long route and 333,566 on the short one. The gaps to 325,000 are 14,483 and 8,566 instructions. Total modeled misses fell on both routes and the linked image uses 447.2 KiB less memory.

The long script runs for 2,000 frames and the short one for 640. We exclude the first eight frames and select every remaining frame that called `R_RenderPlayerView`. That gives exactly 750 long-route and 413 short-route views for each build. The complete frame includes game logic, the 3D view, masked walls and sprites, HUD and presentation. Host timing includes frame hashing. Automap frames are excluded.

## Complete 3D frames

Instruction columns report guest instructions per frame. P90 uses the nearest rank. FPS shows the median and range of six emulator trials.

| Route | Build | Median | Mean | Below 325k | P90 | Peak | Complete FPS |
|---|---|---:|---:|---:|---:|---:|---:|
| 2,000 | New IR960 | 339,483.0 | 311,848.29 | 349/750 | 500,723 | 595,745 | 98.97 (97.64–99.75) |
| 2,000 | Previous IR960 | 349,044.5 | 319,221.58 | 341/750 | 513,750 | 606,114 | 97.15 (96.39–97.86) |
| 2,000 | Optimized GCC | 692,174.5 | 646,208.00 | 0/750 | 928,279 | 1,102,123 | 58.02 (57.65–58.31) |
| 640 | New IR960 | 333,566 | 334,463.98 | 187/413 | 439,190 | 599,481 | 86.04 (84.49–86.33) |
| 640 | Previous IR960 | 339,746 | 342,051.65 | 168/413 | 450,511 | 611,664 | 84.21 (83.87–84.88) |
| 640 | Optimized GCC | 701,602 | 697,543.99 | 0/413 | 824,446 | 1,043,091 | 52.27 (51.96–52.51) |

| Route | New IR960 compared with | Fewer median instructions | Median FPS change | Faster rounds |
|---|---|---:|---:|---:|
| 2,000 | Previous IR960 | 2.74% | +1.87% | 6/6 |
| 2,000 | Optimized GCC | 50.95% | +70.58% | 6/6 |
| 640 | Previous IR960 | 1.82% | +2.17% | 6/6 |
| 640 | Optimized GCC | 52.46% | +64.61% | 6/6 |

Compared with [previous IR960](lean.md), 8 additional long-route frames and 19 additional short-route frames dropped below 325,000 instructions. None crossed back. Instructions fell in 670 of 750 and 407 of 413 views. The remaining 80 and 6 frames cost more. The measured intervals include guest cache construction and fills.

### Frames near the target

A strict majority below 325,000 would guarantee a median below the target. That takes 27 more long-route frames and 20 more short-route frames, assuming no regressions. Sorting the new build by instruction count gives these closest candidates.

| Route | Frame ranks | Complete instructions | Mean renderer | Mean outside renderer | Renderer share |
|---|---|---:|---:|---:|---:|
| Long | 350–376 | 325,489–339,864 | 297,593 | 35,841 | 89.25% |
| Short | 188–207 | 325,412–333,566 | 283,709 | 45,793 | 86.10% |

Long-route frames 1,551 and 1,556 form the middle pair. Short-route frame 326 is the median. These are useful starting points for profiling wall and plane drawing. Changes still need to cover the full routes because the frame rankings can shift.

### Complete-frame FPS by round

| Round | Long new | Long previous | Long GCC | Short new | Short previous | Short GCC |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 98.24 | 96.54 | 57.65 | 84.49 | 83.88 | 51.96 |
| 2 | 99.75 | 97.86 | 58.02 | 85.99 | 84.32 | 52.18 |
| 3 | 99.01 | 97.16 | 58.17 | 86.09 | 84.10 | 52.51 |
| 4 | 97.64 | 96.39 | 58.01 | 85.33 | 84.64 | 52.32 |
| 5 | 99.09 | 97.14 | 57.92 | 86.33 | 83.87 | 52.22 |
| 6 | 98.92 | 97.61 | 58.31 | 86.14 | 84.88 | 52.35 |

The [trial order](../experiments/views/time.sh) covers every permutation of the three builds. Each route runs in a fresh PyPy process. Within a trial, FPS divides the selected frame count by total measured time for those frames. Host scheduling, interpreter work and JIT compilation affect the result. Physical 80960RS speed remains unmeasured.

## Modeled cache misses per complete 3D frame

The same frames and time boundaries apply here. Each value is the mean number of misses per frame. The profiler models a 16 KiB two-way instruction cache and a 4 KiB data cache with no store allocation. The total counts events without weighting their stall costs.

| Route | Build | Instruction | Data read | Data write | Total |
|---|---|---:|---:|---:|---:|
| 2,000 | New IR960 | 2,101.2 | 32,549.1 | 38,800.3 | 73,450.5 |
| 2,000 | Previous IR960 | 2,285.0 | 32,530.0 | 39,573.1 | 74,388.1 |
| 2,000 | Optimized GCC | 2,991.9 | 36,304.1 | 77,031.5 | 116,327.5 |
| 640 | New IR960 | 2,229.1 | 35,818.8 | 40,975.9 | 79,023.7 |
| 640 | Previous IR960 | 2,415.4 | 35,926.9 | 41,887.0 | 80,229.3 |
| 640 | Optimized GCC | 3,034.7 | 40,055.5 | 76,094.1 | 119,184.4 |

| Change vs previous IR960 | Instruction | Data read | Data write | Total |
|---|---:|---:|---:|---:|
| 2,000 | -8.04% | +0.06% | -1.95% | -1.26% |
| 640 | -7.71% | -0.30% | -2.18% | -1.50% |

Instruction misses and write misses fell on both routes. Long-route data reads increased by about 19 misses per frame. Short-route data reads decreased by about 108. These are counts from the functional emulator. No hardware stall penalties were measured.

## Renderer only

The [renderer timer](../experiments/views/profile.py) starts at `R_RenderPlayerView` and ends at the first `NetUpdate` after the masked pass. These figures use the same selected frames.

| Route | Build | Median | Mean | Renderer FPS |
|---|---|---:|---:|---:|
| 2,000 | New IR960 | 302,505.5 | 272,837.49 | 118.07 (116.51–118.92) |
| 2,000 | Previous IR960 | 311,154.0 | 280,210.78 | 115.17 (114.41–115.98) |
| 2,000 | Optimized GCC | 626,699.5 | 581,780.26 | 67.40 (67.06–67.79) |
| 640 | New IR960 | 290,310 | 290,653.86 | 104.35 (102.54–104.78) |
| 640 | Previous IR960 | 296,317 | 298,241.53 | 101.57 (101.21–102.41) |
| 640 | Optimized GCC | 627,692 | 627,845.95 | 61.23 (60.95–61.51) |

### Where the instructions went

Mean guest instructions saved per view relative to previous IR960, from matched phase counters.

| Route | BSP and walls | Planes | Masked pass | Total |
|---|---:|---:|---:|---:|
| 2,000 | 2,648.1 | 4,591.5 | 133.7 | 7,373.3 |
| 640 | 1,665.2 | 4,847.2 | 1,075.3 | 7,587.7 |

### Modeled renderer cache misses per view

| Route | Build | Instruction misses | Data read misses |
|---|---|---:|---:|
| 2,000 | New IR960 | 1,079.0 | 24,259.1 |
| 2,000 | Previous IR960 | 1,248.1 | 24,227.5 |
| 2,000 | Optimized GCC | 2,017.1 | 24,026.0 |
| 640 | New IR960 | 1,136.3 | 27,160.6 |
| 640 | Previous IR960 | 1,315.4 | 27,257.0 |
| 640 | Optimized GCC | 1,986.6 | 27,377.7 |

## Memory

The link maps give the following sizes in bytes. The last column spans the start of executable text through the end of BSS, including inter-section alignment. It excludes the external WAD, the dynamic heap, stack and host interpreter.

| Build | Executable text | Initialized data | BSS | Linked footprint |
|---|---:|---:|---:|---:|
| New IR960 | 441,840 | 62,856 | 2,200,276 | 2,704,980 |
| Previous IR960 | 417,648 | 62,488 | 2,682,804 | 3,162,948 |
| Optimized GCC | 389,632 | 62,488 | 384,160 | 836,288 |

BSS fell 17.99% to 2.10 MiB. The larger loops, dispatch tables and placement gaps grew text by 24,192 bytes and initialized data by 368 bytes. Overall, IR960 saved 457,968 bytes (14.48%) compared with the prior build. GCC still has the smallest footprint.

## Six changes

The [opt-in late passes](../experiments/slim/lower.py) check the [reviewed inputs](../experiments/slim/reviewed.json). They target the pinned v20 low-detail renderer. The reference resolution, sampling precision, WAD and key scripts are unchanged.

1. **Right-size wall caches.** Reserve 2,560 source columns and 3,200 shaded columns. The two routes used 2,496 and 2,256 source slots and built 3,162 and 1,438 shaded columns. Only 38 shaded slots remained on the long route. Full banks retain the normal lookup path.
2. **Compress lighting metadata.** A [16-bit entry](../experiments/slim/wall.py) holds either a sample count below 640 or a biased page offset in 16-byte units. The metadata for the reduced bank takes 160 KiB. The prior 4,096-column bank used 512 KiB.
3. **Reuse vertical samples.** A texel run writes up to 32 pixel pairs in one pass, up from 12. The last run clips to the exact remaining height. Ordinary columns and posts use height-indexed dispatch tables. The immediate wall loops carry the rounding bias across columns and check the distance sign once per segment.
4. **Reduce plane setup.** [Plane drawing](../experiments/slim/planes.py) reuses the owned flat copy and caches a clamped lighting index alongside the packed step. Pre-shifted fractional components let the high word of an extended multiply supply the projected value. Corrections retain signed fixed-point rounding. Wider inputs keep the general arithmetic.
5. **Fuse masked post clipping and sampling.** For the standard callback and viewport, pass the clipped destination, texture fraction, scale and light directly into the post loop. Unexpected lighting, callbacks and unbounded samples retain fallback paths. The original drawing globals remain visible to the caller.
6. **Reduce conflicts and batch lighting writes.** Two sweeps of sampled instruction-line traces guided placement of hot routines. A separate data gap changes how the tables map to cache sets. The guest packs eight shaded pairs into each aligned quadword store when filling wall and flat lighting tables. Timed runs disable the diagnostic line trace.

The private paths assume the fixed 160 × 168 logical viewport, clipped coordinates, valid texture IDs, stable projection tables and the 32 standard wall lights. The WAD and palette contents must remain immutable. The existing background cache recorded the same 98 and 64 hits, including warm-up. These results cover the two recorded routes. Physical 80960RS timing and memory qualification remain open.

## Verification and reproduction

Run `./run.sh --slim` with the [offline prerequisites](top10.md#verification-and-reproduction). The printed build directory contains a `slim` subdirectory with images, maps and per-frame logs. The [JSON receipt](slim.json) includes binary identities, matched frame numbers, guest instruction series, raw trial times, phase totals and cache counters.

- Both control images match the [previous study](lean.json) byte for byte. The benchmark keeps 28 game functions and two newlib routines. Optimized GCC uses patched3 GCC 3.3.6 with `-O2 -funroll-loops`.
- Each build matched all 3,320 reference frames across four scripts, passed 13,468 kernel checks and passed 30,740 shared linked cases. The new build repeated the 823 prior private checks and passed [227 additional cases](../experiments/slim/probes.py) for the fused post path and columns with multiple separate posts.
- The [audit](../experiments/slim/record.py) verifies link order, binary hashes, all frame hashes, view selection, instruction series and timer bounds. Per-frame cache counters sum to the profiler totals after warm-up. Guest counts repeated exactly across six trials per build and timed route.
