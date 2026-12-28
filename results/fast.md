# Median cost of complete Doom frames

[All studies](../docs/improvements.md#all-studies-in-order) · [Previous · median](median.md) · [Next · lean](lean.md) · [Raw data](fast.json)

The new IR960 build brought the median complete 3D frame below 375,000 guest instructions on both emulator routes. The long route cleared the target by **6,899.5** instructions and the short route by **10,530**.

The long script runs for 2,000 frames and the short one for 640. We exclude the first eight frames and select every remaining frame that called `R_RenderPlayerView`. That gives exactly 750 long-route and 413 short-route views for each build. The complete frame includes game logic, the 3D view, masked walls and sprites, HUD and presentation. Host timing includes frame hashing. Automap frames are excluded.

## Complete 3D frames

Instruction columns report guest instructions per frame. P90 uses the nearest rank. FPS shows the median and range of six emulator trials.

| Route | Build | Median | Mean | Below 375k | P90 | Peak | Complete FPS |
|---|---|---:|---:|---:|---:|---:|---:|
| 2,000 | New IR960 | 368,100.5 | 333,708.39 | 381/750 | 532,308 | 613,030 | 87.81 (87.17–89.48) |
| 2,000 | Previous IR960 | 397,795.5 | 351,945.68 | 357/750 | 565,791 | 646,509 | 85.90 (83.70–87.55) |
| 2,000 | Optimized GCC | 692,174.5 | 646,208.00 | 145/750 | 928,279 | 1,102,123 | 55.50 (52.59–56.14) |
| 640 | New IR960 | 364,470 | 356,335.77 | 229/413 | 467,727 | 623,906 | 77.70 (75.11–79.62) |
| 640 | Previous IR960 | 392,057 | 377,099.17 | 186/413 | 507,119 | 625,477 | 75.47 (74.34–76.89) |
| 640 | Optimized GCC | 701,602 | 697,543.99 | 0/413 | 824,446 | 1,043,091 | 50.75 (49.20–51.51) |

| Route | New IR960 compared with | Fewer median instructions | Median FPS change | Faster rounds |
|---|---|---:|---:|---:|
| 2,000 | Previous IR960 | 7.46% | +2.22% | 6/6 |
| 2,000 | Optimized GCC | 46.82% | +58.21% | 6/6 |
| 640 | Previous IR960 | 7.04% | +2.95% | 6/6 |
| 640 | Optimized GCC | 48.05% | +53.11% | 6/6 |

Compared with [previous IR960](median.md), 24 more long-route frames and 43 more short-route frames dropped below 375,000 instructions. None crossed back. The candidate reduced instructions in 729 of 750 long-route frames and 410 of 413 short-route frames. The 21 and 3 remaining frames cost more. The timing includes all measured cache setup and fills.

### Complete-frame FPS by round

| Round | Long new | Long previous | Long GCC | Short new | Short previous | Short GCC |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 89.48 | 87.55 | 55.45 | 78.07 | 76.89 | 50.83 |
| 2 | 89.24 | 86.40 | 56.14 | 79.62 | 76.56 | 51.02 |
| 3 | 87.29 | 85.41 | 52.59 | 78.04 | 75.36 | 49.20 |
| 4 | 87.27 | 85.38 | 54.80 | 75.72 | 75.56 | 51.51 |
| 5 | 87.17 | 83.70 | 55.56 | 75.11 | 74.34 | 49.93 |
| 6 | 88.33 | 86.74 | 55.81 | 77.36 | 75.38 | 50.67 |

The [trial order](../experiments/views/time.sh) covers every permutation of the three builds. Each route runs in a fresh PyPy process. Within a trial, FPS divides the selected frame count by total measured time for those frames. Host scheduling, interpreter work and JIT compilation affect the result. Physical 80960RS speed remains unmeasured.

## Renderer only

The [renderer timer](../experiments/views/profile.py) starts at `R_RenderPlayerView` and ends at the first `NetUpdate` after the masked pass. These figures use the same selected frames.

| Route | Build | Median | Mean | Renderer FPS |
|---|---|---:|---:|---:|
| 2,000 | New IR960 | 331,701.5 | 294,697.59 | 103.38 (102.72–105.22) |
| 2,000 | Previous IR960 | 360,381.0 | 312,934.88 | 101.08 (98.71–102.86) |
| 2,000 | Optimized GCC | 626,699.5 | 581,780.26 | 64.78 (61.48–65.37) |
| 640 | New IR960 | 322,556 | 312,525.65 | 92.86 (90.18–95.13) |
| 640 | Previous IR960 | 352,311 | 333,289.06 | 90.46 (89.47–91.80) |
| 640 | Optimized GCC | 627,692 | 627,845.95 | 59.66 (57.93–60.46) |

### Where the instructions went

Mean guest instructions saved per view relative to previous IR960, from matched phase counters.

| Route | BSP and walls | Planes | Masked pass | Total |
|---|---:|---:|---:|---:|
| 2,000 | 1,266.1 | 12,622.3 | 4,348.9 | 18,237.3 |
| 640 | 1,049.4 | 15,804.3 | 3,909.7 | 20,763.4 |

### Modeled renderer cache misses per view

| Route | Build | Instruction misses | Data read misses |
|---|---|---:|---:|
| 2,000 | New IR960 | 2,074.5 | 24,741.0 |
| 2,000 | Previous IR960 | 1,499.2 | 22,043.6 |
| 2,000 | Optimized GCC | 2,017.1 | 24,026.0 |
| 640 | New IR960 | 1,960.1 | 27,991.8 |
| 640 | Previous IR960 | 1,551.4 | 24,027.5 |
| 640 | Optimized GCC | 1,986.6 | 27,377.7 |

## Six changes

The [opt-in IR960 passes](../experiments/fast/lower.py) verify the [input assembly and previous object](../experiments/fast/reviewed.json). The changes affect seven compiled functions on the pinned v20 low-detail route.

1. **Pre-shade frequently drawn flats.** The guest counts samples for each translated floor or ceiling texture and light level. At 8,192 samples it can build a 64 × 64 table of paired pixels. This removes a lighting lookup per sample. The cache holds up to 64 shaded tables.
2. **Shorten packed span indexing.** The [flat layout](../experiments/fast/flats.py) interleaves 16 textures in a 1,024-element row. It uses the packed Y bits directly, preserving all fractional bits and the original carry into X. Each sample takes five instructions with a shaded table or six with an unshaded one, down from seven.
3. **Specialize solid walls.** The [solid loop](../experiments/fast/objects.py) keeps the texture, projection parameters and lighting table in registers across three or more immediate columns. Short, deferred and two-sided cases keep the previous paths.
4. **Cache packed projection steps.** Refresh the packed X and Y increment on every public or private row-cache miss. Reuse it for matching heights without changing fixed-point rounding.
5. **Index sprite visibility.** When at least eight sprites and 16 wall segments are present, build five ordered lists of segments covering 32 logical columns each. Sprites contained in one interval use its list. Wider sprites retain the original reverse scan.
6. **Fuse masked column setup.** Pass clipped bounds and texture coordinates directly into paired post drawing. The fallback handles clamping, alternate callbacks and special lighting.

### Cost and limits

The linked executable grew by 4,704 bytes to 404,752. Static zero-initialized storage (BSS) grew by **606,080 bytes** to 1,156,512. The larger footprint and strided accesses matter on the card. The emulator recorded more instruction and data read misses on both routes. The build remains opt-in pending physical memory and timing checks.

Each route used 12 of 16 flat slots. The long route filled 61 of 64 lighting tables and the short one filled 63. Fills run on the emulated i960. A full table bank falls back to on-demand lighting, and unavailable flat slots fall back to ordinary plane drawing. The cache assumes immutable WAD contents and lighting tables throughout each process. It keys translated lumps by their index relative to the first flat. A changed palette address bypasses the banks. This version has no eviction or WAD reload support. The earlier background cache recorded the same 98 and 64 hits as before, including warm-up.

## Verification and reproduction

Run `./run.sh --fast` using the [offline prerequisites](top10.md#verification-and-reproduction). The `fast` subdirectory of the printed build directory contains the linked images, maps and per-frame logs. The [JSON report](fast.json) includes frame numbers and aligned instruction counts, all timing samples, code sizes, cache usage and hashes.

- The controls match [9f75cc2](median.json) byte for byte. The benchmark keeps the same 28 game functions and two newlib routines. Optimized GCC uses patched3 GCC 3.3.6 with `-O2 -funroll-loops`.
- Each build matched all 3,320 reference frames across four scripts, passed 13,468 kernel checks and passed 30,740 shared linked cases. The new build repeated the previous 432 private checks and passed [246 more](../experiments/fast/probes.py) for table capacity, alignment, ordered clipping, post bounds and solid walls. The synthetic direct-test data area moved above the enlarged BSS. Timed runs keep the same emulator memory map.
- The [audit](../experiments/fast/record.py) verifies the link order, input and binary identities, reference hashes, frame selection, instruction series, cache counts and timer bounds. Guest instruction counts repeated exactly across six trials for each build and route.
