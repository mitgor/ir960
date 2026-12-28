# Median cost of complete Doom frames and cache misses

[All studies](../docs/improvements.md#all-studies-in-order) · [Previous · fast](fast.md) · [Next · slim](slim.md) · [Raw data](lean.json)

**IR960 met the 350,000-instruction median target on both emulator routes.** The long route cleared it by 955.5 instructions, the short route by 10,254. Across complete 3D frames, instruction and data-read misses fell, while write misses rose. The new caches require 1.46 MiB of additional static storage.

The long script runs for 2,000 frames and the short one for 640. We exclude the first eight frames and select every remaining frame that called `R_RenderPlayerView`. That gives exactly 750 long-route and 413 short-route views for each build. The complete frame includes game logic, the 3D view, masked walls and sprites, HUD and presentation. Host timing includes frame hashing. Automap frames are excluded.

## Complete 3D frames

Instruction columns report guest instructions per frame. P90 uses the nearest rank. FPS shows the median and range of six emulator trials.

| Route | Build | Median | Mean | Below 350k | P90 | Peak | Complete FPS |
|---|---|---:|---:|---:|---:|---:|---:|
| 2,000 | New IR960 | 349,044.5 | 319,221.58 | 377/750 | 513,750 | 606,114 | 89.58 (88.64–90.61) |
| 2,000 | Previous IR960 | 368,100.5 | 333,708.39 | 352/750 | 532,308 | 613,030 | 84.78 (82.49–85.90) |
| 2,000 | Optimized GCC | 692,174.5 | 646,208.00 | 98/750 | 928,279 | 1,102,123 | 53.90 (53.68–54.05) |
| 640 | New IR960 | 339,746 | 342,051.65 | 221/413 | 450,511 | 611,664 | 77.38 (77.10–77.88) |
| 640 | Previous IR960 | 364,470 | 356,335.77 | 179/413 | 467,727 | 623,906 | 74.60 (74.01–75.48) |
| 640 | Optimized GCC | 701,602 | 697,543.99 | 0/413 | 824,446 | 1,043,091 | 48.29 (47.98–48.66) |

| Route | New IR960 compared with | Fewer median instructions | Median FPS change | Faster rounds |
|---|---|---:|---:|---:|
| 2,000 | Previous IR960 | 5.18% | +5.66% | 6/6 |
| 2,000 | Optimized GCC | 49.57% | +66.20% | 6/6 |
| 640 | Previous IR960 | 6.78% | +3.73% | 6/6 |
| 640 | Optimized GCC | 51.58% | +60.24% | 6/6 |

Compared with [previous IR960](fast.md), 25 additional long-route frames and 42 additional short-route frames fell below 350,000 instructions. None crossed back. The candidate improved 701 of 750 long-route frames and 409 of 413 short-route frames. The other 49 and 4 frames cost more. The counts include cache construction during measured frames.

### Complete-frame FPS by round

| Round | Long new | Long previous | Long GCC | Short new | Short previous | Short GCC |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 90.61 | 84.66 | 53.68 | 77.10 | 75.10 | 48.51 |
| 2 | 89.47 | 85.35 | 53.85 | 77.46 | 74.23 | 47.98 |
| 3 | 89.69 | 82.49 | 53.97 | 77.38 | 74.82 | 48.32 |
| 4 | 89.75 | 85.90 | 53.95 | 77.38 | 75.48 | 48.26 |
| 5 | 89.29 | 84.91 | 54.05 | 77.88 | 74.01 | 48.66 |
| 6 | 88.64 | 84.56 | 53.82 | 77.11 | 74.38 | 48.24 |

The [trial order](../experiments/views/time.sh) covers every permutation of the three builds. Each route runs in a fresh PyPy process. Within a trial, FPS divides the selected frame count by total measured time for those frames. Host scheduling, interpreter work and JIT compilation affect the result. Physical 80960RS speed remains unmeasured.

## Modeled cache misses per complete 3D frame

The same frames and time boundaries apply here. Each value is the mean number of misses per frame. The profiler models a 16 KiB two-way instruction cache and a 4 KiB data cache with no store allocation. The total counts events without weighting their stall costs.

| Route | Build | Instruction | Data read | Data write | Total |
|---|---|---:|---:|---:|---:|
| 2,000 | New IR960 | 2,285.0 | 32,530.0 | 39,573.1 | 74,388.1 |
| 2,000 | Previous IR960 | 3,088.7 | 33,026.5 | 38,930.4 | 75,045.6 |
| 2,000 | Optimized GCC | 2,991.9 | 36,304.1 | 77,031.5 | 116,327.5 |
| 640 | New IR960 | 2,415.4 | 35,926.9 | 41,887.0 | 80,229.3 |
| 640 | Previous IR960 | 3,036.0 | 36,657.3 | 41,395.0 | 81,088.3 |
| 640 | Optimized GCC | 3,034.7 | 40,055.5 | 76,094.1 | 119,184.4 |

| Change vs previous IR960 | Instruction | Data read | Data write | Total |
|---|---:|---:|---:|---:|
| 2,000 | -26.02% | -1.50% | +1.65% | -0.88% |
| 640 | -20.44% | -1.99% | +1.19% | -1.06% |

On the long route the increase in write misses outweighed the reduction in data reads. Instruction-cache savings brought the total down. On the short route combined data misses and total misses both fell. The cache model and host interpreter measure different costs.

## Renderer only

The [renderer timer](../experiments/views/profile.py) starts at `R_RenderPlayerView` and ends at the first `NetUpdate` after the masked pass. These figures use the same selected frames.

| Route | Build | Median | Mean | Renderer FPS |
|---|---|---:|---:|---:|
| 2,000 | New IR960 | 311,154.0 | 280,210.78 | 106.80 (105.69–107.88) |
| 2,000 | Previous IR960 | 331,701.5 | 294,697.59 | 100.16 (97.42–101.30) |
| 2,000 | Optimized GCC | 626,699.5 | 581,780.26 | 62.99 (62.58–63.18) |
| 640 | New IR960 | 296,317 | 298,241.53 | 93.86 (93.74–94.60) |
| 640 | Previous IR960 | 322,556 | 312,525.65 | 89.54 (89.08–90.74) |
| 640 | Optimized GCC | 627,692 | 627,845.95 | 56.88 (56.59–57.33) |

### Where the instructions went

Mean guest instructions saved per view relative to previous IR960, from matched phase counters.

| Route | BSP and walls | Planes | Masked pass | Total |
|---|---:|---:|---:|---:|
| 2,000 | 9,846.4 | 3,520.0 | 1,120.4 | 14,486.8 |
| 640 | 9,594.2 | 3,440.0 | 1,249.9 | 14,284.1 |

### Modeled renderer cache misses per view

| Route | Build | Instruction misses | Data read misses |
|---|---|---:|---:|
| 2,000 | New IR960 | 1,248.1 | 24,227.5 |
| 2,000 | Previous IR960 | 2,074.5 | 24,741.0 |
| 2,000 | Optimized GCC | 2,017.1 | 24,026.0 |
| 640 | New IR960 | 1,315.4 | 27,257.0 |
| 640 | Previous IR960 | 1,960.1 | 27,991.8 |
| 640 | Optimized GCC | 1,986.6 | 27,377.7 |

## Six changes

The [opt-in IR960 passes](../experiments/lean/lower.py) check the [reviewed inputs](../experiments/lean/reviewed.json) before transforming five compiled routines. These are specific to the pinned v20 low-detail renderer. The reference screen resolution, sampling precision, WAD and key scripts are unchanged.

1. **Keep unshaded flats contiguous.** The [plane sweep](../experiments/lean/plane.py) stores each unshaded 64 × 64 floor or ceiling texture together. This avoids jumping 1,024 bytes between rows. Shaded flats keep the packed lookup from the previous build.
2. **Pre-shade frequently sampled walls.** The [wall cache](../experiments/lean/wall.py) counts samples separately by texture, wrapped column and light. At 640 samples it can build a 128-entry table of paired pixels. The guest performs every conversion and checks the available lump or composite extent first.
3. **Choose the column loop by scale.** Magnified walls retain the repeated-texel loop. Other eligible walls use cached lighting when ready. Checked masked posts with a unit step read consecutive bytes in groups of eight. Column entry tables combine a destination adjustment with a branch address.
4. **Specialize immediate segments.** Select the solid or two-sided loop once per segment. Keep the projection constants and lighting table in registers and send clipped bounds directly to the private column entry. Deferred drawing and special lighting retain their existing paths.
5. **Reuse projection data.** Cache distance scale, sine and cosine by screen X and view angle. Carry unchanged edges forward in the plane sweep. A width table selects the exact entry and end of the partially unrolled shaded span, retaining the existing fixed-point arithmetic.
6. **Separate hot code in the instruction cache.** A diagnostic replay sampled instruction-line transitions in the first 130 frames. Moving the wall loop by 15 sets took 240 bytes of leading padding. Another 7,952 bytes preserve the set mapping of subsequent objects. The measured runs use the standard profiler with the diagnostic trace disabled.

### Memory and limits

Executable text grew by 12,896 bytes to 417,648. Zero-initialized storage grew by 1,526,292 bytes to 2,682,804. The cache reserves 4,096 source columns, 32 counters or pointers per column and 3,584 shaded columns. The two routes used 2,496 and 2,256 source slots and built 3,162 and 1,438 shaded columns, respectively. Full banks keep drawing with ordinary lookups. The previous stationary-background cache recorded the same 98 and 64 hits, including warm-up.

The private paths assume valid clipped coordinates and texture IDs, the fixed 160 × 168 logical viewport, stable projection tables and the 32 standard wall light levels. The wall code retains zone owner slots and offsets so a purge forces source resolution again. A changed palette address bypasses the wall cache. The WAD and palette contents must remain immutable. The private immediate loop leaves scratch drawing globals unspecified after use. This configuration still needs memory and timing checks on the physical card.

## Verification and reproduction

Run `./run.sh --lean` with the [offline prerequisites](top10.md#verification-and-reproduction). The printed build directory contains a `lean` subdirectory with images, maps and per-frame logs. The [JSON receipt](lean.json) includes binary identities, matched frame numbers, guest instruction series, raw trial times, phase totals and cache counters.

- Both control images match the [previous study](fast.json) byte for byte. The benchmark keeps 28 game functions and two newlib routines. Optimized GCC uses patched3 GCC 3.3.6 with `-O2 -funroll-loops`.
- Each build matched all 3,320 reference frames across four scripts, passed 13,468 kernel checks and passed 30,740 shared linked cases. The new build repeated the 678 prior private checks and passed [145 additional cases](../experiments/lean/probes.py) covering wall tiers, clipping, light selection, capacity, short sources and zone reloads. Only synthetic tests move their data and stack above the enlarged BSS.
- The [audit](../experiments/lean/record.py) checks link order, binary hashes, all frame hashes, view selection, instruction series and timer bounds. Per-frame cache counters sum to the profiler totals after warm-up. Guest counts repeated exactly across six trials per build and timed route.
