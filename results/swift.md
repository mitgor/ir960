# IR960 complete Doom frames below 325,000 instructions

[All studies](../docs/improvements.md#all-studies-in-order) · [Previous · slim](slim.md) · [Raw data](swift.json)

**Both routes met the median target.** The new build reached 324,697 guest instructions on the long route and 316,142 on the short route. Total modeled misses fell 0.63% and 0.23%. The linked image shrank by 85.25 KiB. The two measured routes also supplied the lighting profile.

The long script runs for 2,000 frames and the short one for 640. We exclude the first eight frames and select every remaining frame that called `R_RenderPlayerView`. That gives exactly 750 long-route and 413 short-route views for each build. The complete frame includes game logic, the 3D view, masked walls and sprites, HUD and presentation. Host timing includes frame hashing. Automap frames are excluded.

## Complete 3D frames

Instruction columns report guest instructions per frame. P90 uses the nearest rank. FPS shows the median and range of six emulator trials.

| Route | Build | Median | Mean | Below 325k | P90 | Peak | Complete FPS |
|---|---|---:|---:|---:|---:|---:|---:|
| 2,000 | New IR960 | 324,697.0 | 296,936.00 | 376/750 | 474,669 | 578,730 | 101.28 (100.88–101.48) |
| 2,000 | Previous IR960 | 339,483.0 | 311,848.29 | 349/750 | 500,723 | 595,745 | 99.75 (99.34–100.21) |
| 2,000 | Optimized GCC | 692,174.5 | 646,208.00 | 0/750 | 928,279 | 1,102,123 | 58.17 (57.48–58.36) |
| 640 | New IR960 | 316,142 | 319,530.85 | 217/413 | 424,637 | 577,368 | 87.09 (85.87–87.32) |
| 640 | Previous IR960 | 333,566 | 334,463.98 | 187/413 | 439,190 | 599,481 | 86.52 (85.93–87.00) |
| 640 | Optimized GCC | 701,602 | 697,543.99 | 0/413 | 824,446 | 1,043,091 | 52.45 (52.21–52.77) |

| Route | New IR960 compared with | Fewer median instructions | Median FPS change | Faster rounds |
|---|---|---:|---:|---:|
| 2,000 | Previous IR960 | 4.36% | +1.53% | 6/6 |
| 2,000 | Optimized GCC | 53.09% | +74.09% | 6/6 |
| 640 | Previous IR960 | 5.22% | +0.66% | 4/6 |
| 640 | Optimized GCC | 54.94% | +66.05% | 6/6 |

Compared with [previous IR960](slim.md), 27 additional long-route frames and 30 additional short-route frames dropped below 325,000 instructions. None crossed back. Instructions fell in 748 of 750 and 412 of 413 views. The exceptions were long-route frames 80 and 1,109 and short-route frame 301.

The long route cleared the target by only **303 instructions**. Its middle pair was frame 1,163 at 324,664 and frame 1,556 at 324,730. Short-route frame 319 was the median, 8,858 instructions below the target. Large individual frames still exceed 500,000 instructions on both routes.

### Complete-frame FPS by round

| Round | Long new | Long previous | Long GCC | Short new | Short previous | Short GCC |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 101.22 | 99.61 | 58.31 | 86.98 | 87.00 | 52.21 |
| 2 | 101.33 | 99.90 | 57.48 | 87.20 | 86.63 | 52.77 |
| 3 | 101.48 | 99.47 | 58.36 | 87.32 | 86.72 | 52.57 |
| 4 | 101.20 | 100.21 | 57.96 | 87.22 | 85.93 | 52.27 |
| 5 | 101.36 | 100.10 | 58.16 | 85.87 | 86.40 | 52.49 |
| 6 | 100.88 | 99.34 | 58.19 | 86.54 | 86.36 | 52.41 |

The [trial order](../experiments/views/time.sh) covers every permutation of the three builds. Each route runs in a fresh PyPy process. Within a trial, FPS divides the selected frame count by total measured time for those frames. Host scheduling, interpreter work and JIT compilation affect the result. Physical 80960RS speed remains unmeasured.

## Modeled cache misses per complete 3D frame

The same frames and time boundaries apply here. Each value is the mean number of misses per frame. The profiler models a 16 KiB two-way instruction cache and a 4 KiB data cache with no store allocation. The total counts events without weighting their stall costs.

| Route | Build | Instruction | Data read | Data write | Total |
|---|---|---:|---:|---:|---:|
| 2,000 | New IR960 | 2,278.8 | 32,114.2 | 38,591.5 | 72,984.5 |
| 2,000 | Previous IR960 | 2,101.2 | 32,549.1 | 38,800.3 | 73,450.5 |
| 2,000 | Optimized GCC | 2,991.9 | 36,304.1 | 77,031.5 | 116,327.5 |
| 640 | New IR960 | 2,431.9 | 35,557.1 | 40,851.0 | 78,840.0 |
| 640 | Previous IR960 | 2,229.1 | 35,818.8 | 40,975.9 | 79,023.7 |
| 640 | Optimized GCC | 3,034.7 | 40,055.5 | 76,094.1 | 119,184.4 |

| Change vs previous IR960 | Instruction | Data read | Data write | Total |
|---|---:|---:|---:|---:|
| 2,000 | +8.45% | -1.34% | -0.54% | -0.63% |
| 640 | +9.10% | -0.73% | -0.30% | -0.23% |

The larger loops increased instruction misses on both routes. Fewer data-read and data-write misses more than offset that cost in the unweighted total. Hardware stall penalties are unmeasured.

## Renderer only

The [renderer timer](../experiments/views/profile.py) starts at `R_RenderPlayerView` and ends at the first `NetUpdate` after the masked pass. These figures use the same selected frames.

| Route | Build | Median | Mean | Renderer FPS |
|---|---|---:|---:|---:|
| 2,000 | New IR960 | 288,250.5 | 259,715.99 | 121.47 (121.01–121.73) |
| 2,000 | Previous IR960 | 302,505.5 | 272,837.49 | 119.01 (118.57–119.50) |
| 2,000 | Optimized GCC | 626,699.5 | 581,780.26 | 67.64 (66.69–67.87) |
| 640 | New IR960 | 273,800 | 277,588.90 | 106.36 (104.84–106.67) |
| 640 | Previous IR960 | 290,310 | 290,653.86 | 104.96 (104.14–105.45) |
| 640 | Optimized GCC | 627,692 | 627,845.95 | 61.47 (61.16–61.76) |

### Where the instructions went

Mean guest instructions saved per complete 3D frame compared with previous IR960. The last two columns include work outside the renderer.

| Route | BSP and walls | Planes | Masked pass | Outside renderer | Total |
|---|---:|---:|---:|---:|---:|
| 2,000 | 9,249.8 | 2,166.7 | 1,705.0 | 1,790.8 | 14,912.3 |
| 640 | 7,499.1 | 3,407.5 | 2,158.3 | 1,868.2 | 14,933.1 |

### Modeled renderer cache misses per view

| Route | Build | Instruction misses | Data read misses |
|---|---|---:|---:|
| 2,000 | New IR960 | 1,259.5 | 24,180.8 |
| 2,000 | Previous IR960 | 1,079.0 | 24,259.1 |
| 2,000 | Optimized GCC | 2,017.1 | 24,026.0 |
| 640 | New IR960 | 1,348.1 | 27,252.4 |
| 640 | Previous IR960 | 1,136.3 | 27,160.6 |
| 640 | Optimized GCC | 1,986.6 | 27,377.7 |

## Memory

The link maps give the following sizes in bytes. The footprint spans executable text through the end of BSS and includes inter-section alignment. It excludes the external WAD, guest heap and stack, and the host interpreter.

| Build | Text including tables | Initialized data | BSS | Linked footprint |
|---|---:|---:|---:|---:|
| New IR960 | 514,944 | 66,264 | 2,036,468 | 2,617,684 |
| Previous IR960 | 441,840 | 62,856 | 2,200,276 | 2,704,980 |
| Optimized GCC | 389,632 | 62,488 | 384,160 | 836,288 |

Reducing the lighting bank freed 160 KiB. New projection state and alignment left a net BSS reduction of 163,808 bytes. Wider loops, tables and placement gaps grew text by 73,104 bytes and initialized data by 3,408. The linked footprint fell **87,296 bytes (85.25 KiB, 3.23%)**. GCC still uses the least memory. The emulator reported 6,577,024 bytes of guest heap and the same maximum frame pointer for every timed build. The heap counter measures the guest arena allocation and gives no breakdown of live Doom objects.

## Six optimizations

The [opt-in late passes](../experiments/swift/lower.py) operate on ten [reviewed assembly inputs](../experiments/swift/reviewed.json). The engine still replaces the same 28 game functions and two newlib routines. The workload keeps the same WAD, viewport, lighting and sampling precision.

1. **Wall lighting.** Replace per-frame training counters with a [profile of useful lights](../experiments/swift/lights.json) for each texture column. A bit test filters requests before reading the page table. Shrink the bank from 3,200 to 2,560 pages. The guest built 2,506 and 1,838 pages on demand. A short source lump, an unselected light or a full bank retains the source-sampling path.
2. **Wall drawing and clipping.** [Specialize the wall loops](../experiments/swift/wall.py) for missing floor or ceiling work. Keep the vertical center in a register across tier calls, reuse the clamped angle and copy disjoint clip arrays directly. Opaque samples use 32-row blocks.
3. **Plane spans.** [Hoist the scale conversion](../experiments/swift/planes.py) out of row misses and anchor the shaded kernel at the exclusive right edge. Each span enters a straight-line strip at its actual width. A separate path skips an X calculation only when the high half of the step is zero and packed Y carries cannot change the X sample.
4. **Masked posts and patches.** Reject empty columns early. Draw short posts in the clipping loop after validating both endpoints. Use a length-indexed vertical copy for HUD patches. Long or exceptional sprite posts keep their general path.
5. **Visplane clears and cache placement.** Use [naturally aligned stores](../experiments/swift/fill.py) for common 320-byte clears, plus exact aligned 16- and 800-byte zero fills. An offline sweep of sampled instruction lines guided routine placement. A separate sweep of data accesses selected 3,408 bytes of additional padding. Both traces were disabled during timing.
6. **Stationary actors.** Inline the frequent stationary path in the thinker loop. Choose aligned loads for each of the four possible word alignments. Movement, respawn checks and state changes retain the original callback.

### Scope of the profile

Both timed routes contributed to the lighting hints. They are training workloads. The results do not establish the performance gain on unseen maps. The [training tool](../experiments/swift/train.py) observes the previous image's wall requests. It ranks texture, column and light combinations by the number of eligible samples plus seven per request as an estimate of setup work. It keeps the top 2,700 across both routes. The hints contain no frame numbers, WAD pixels or rendered data. All cache construction and fills occur in the guest. The previous background cache recorded the same 98 and 64 hits including warm-up.

The private paths assume the fixed 160 × 168 logical viewport, clipped coordinates, valid texture IDs, stable projection tables and the 32 standard wall lights. The WAD and palette must remain immutable. The build remains opt-in.

## Verification and reproduction

Run `./run.sh --swift` with the [offline prerequisites](top10.md#verification-and-reproduction). The printed build directory contains a `swift` subdirectory with images, maps and per-frame logs. The [JSON receipt](swift.json) includes binary identities, matched frame numbers, guest instruction series, raw trial times, phase totals and cache counters.

- Both control images match the [previous study](slim.json) byte for byte. The optimized GCC build uses patched3 GCC 3.3.6 with `-O2 -funroll-loops`.
- Each build matched all 3,320 reference frames across four scripts, passed 13,468 kernel checks and passed 30,740 shared linked cases. The new build repeated the 1,050 earlier private cases and passed [700 more](../experiments/swift/probes.py) covering actor alignment and movement, exact memory fills and all 160 span widths.
- The [audit](../experiments/swift/record.py) verifies link order, binary hashes, all frame hashes, view selection, instruction series and timer bounds. Post-warm-up cache counters sum to the profiler totals. Guest counts repeated exactly across six trials per build and timed route.
- The lighting profile reproduced from the previous IR960 image. To recheck it independently, set `I960_ROOT` and `I960_WORK` as for the build and run `PYTHONPATH=. pypy3 experiments/swift/train.py "$build/swift"` from the repository root, with `build` set to the printed directory.
