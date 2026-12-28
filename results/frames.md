# Complete 3D frames on the i960 emulator

[All studies](../docs/improvements.md#all-studies-in-order) · [Previous · views](views.md) · [Next · median](median.md) · [Raw data](frames.json)

The new IR960 build averaged **369,110 guest instructions per complete 3D frame** on the long route and **396,862** on the short route. Both averages cleared 400,000, with 30,890 and 3,138 instructions to spare. The median frame still exceeded the target on both routes.

## Complete frames with a 3D view

These figures include game logic, the 3D scene, masked walls and sprites, HUD, presentation and frame hashing in the host timing. The 2,000-frame script produced 750 measured 3D frames and the 640-frame script produced 413. Both samples exclude eight warm-up frames and every automap frame. FPS cells show the median and full range of six trials.

| Build | Long instructions/frame | Long FPS | Short instructions/frame | Short FPS |
|---|---:|---:|---:|---:|
| New IR960 | 369,109.85 | 79.47 (75.86–85.03) | 396,861.83 | 70.05 (64.78–74.08) |
| Previous IR960 | 397,020.49 | 80.12 (78.74–84.12) | 435,547.54 | 68.99 (65.33–73.43) |
| Optimized GCC | 646,208.00 | 55.31 (54.99–58.28) | 697,543.99 | 49.83 (49.07–52.71) |

| Route | Compared with | Fewer instructions | Median FPS change | Faster rounds |
|---|---|---:|---:|---:|
| 2,000 | Previous IR960 | 7.03% | -0.82% | 3/6 |
| 2,000 | Optimized GCC | 42.88% | +43.68% | 6/6 |
| 640 | Previous IR960 | 8.88% | +1.53% | 5/6 |
| 640 | Optimized GCC | 43.11% | +40.57% | 6/6 |

| Distribution for new IR960 | Long | Short |
|---|---:|---:|
| Frames under 400,000 | 359/750 | 200/413 |
| Median instructions | 424,702.5 | 411,260 |
| Maximum instructions | 671,934 | 669,505 |

### Complete-frame FPS by round

| Round | Long IR960 | Long previous | Long GCC | Short IR960 | Short previous | Short GCC |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 80.14 | 79.38 | 55.11 | 70.99 | 68.90 | 49.85 |
| 2 | 79.43 | 78.74 | 55.44 | 69.45 | 68.60 | 49.80 |
| 3 | 79.50 | 80.08 | 55.17 | 69.56 | 69.08 | 49.81 |
| 4 | 78.01 | 80.29 | 54.99 | 70.53 | 65.33 | 49.07 |
| 5 | 75.86 | 80.16 | 55.79 | 64.78 | 73.31 | 51.19 |
| 6 | 85.03 | 84.12 | 58.28 | 74.08 | 73.43 | 52.71 |

The two IR960 timing ranges overlap. The new build beat previous IR960 in three of six long-route rounds and five of six short-route rounds. These small changes do not establish a consistent FPS gain. An independent linked test ran briefly during the first two rounds. I retained all samples. The interpreter also processes each quadword memory operation one word at a time, so lower guest instruction counts need not translate proportionally to host FPS.

## Renderer only

The renderer timer runs from entry to `R_RenderPlayerView` to the first `NetUpdate` after the masked pass. These measurements cover the same views as the complete-frame table.

| Build | Long instructions/frame | Long FPS | Short instructions/frame | Short FPS |
|---|---:|---:|---:|---:|
| New IR960 | 330,099.05 | 92.19 (88.03–98.13) | 353,051.71 | 82.64 (76.82–86.87) |
| Previous IR960 | 356,310.69 | 93.03 (91.50–97.33) | 390,038.42 | 81.32 (77.39–86.01) |
| Optimized GCC | 581,780.26 | 64.53 (64.13–67.57) | 627,845.95 | 58.60 (57.83–61.69) |

## Where the savings came from

The two stages below use the same previous IR960 binary as the baseline. A single additional profile per route isolates the five loop changes. All figures are guest instructions per complete 3D frame.

| Build or difference | Long | Short |
|---|---:|---:|
| Previous IR960 | 397,020.49 | 435,547.54 |
| Five loop changes | 388,117.32 | 422,459.93 |
| With opaque background reuse | 369,109.85 | 396,861.83 |
| Saved by the five loop changes | 8,903.17 | 13,087.61 |
| Additional savings from reuse | 19,007.48 | 25,598.10 |

The [late passes](../experiments/frames/lower.py) specialize the [reviewed schedules](../experiments/frames/reviewed.json) for the pinned v20 engine.

1. Reuse a shaded texel across up to 12 rows of a bounded, slowly advancing sprite post. Keep its full 16.16 index, including rows above 127.
2. Double the regular and bounded column loops to 16 rows. A table of entry addresses accounts for the longer i960 stores at large offsets.
3. Double the packed span loop to 32 samples and terminate it by comparing the destination with the end pointer.
4. Copy aligned screens in 640-byte groups using quadword transfers. Preserve the existing fallback paths for other alignments.
5. Keep wall position, scale and fractions in local registers through textured segments. The reviewed callbacks read the published drawing inputs. Write the final accumulators at segment exit.
6. Reuse the [opaque viewport](../experiments/frames/opaque.py) when the camera, ordered wall commands, plane geometry, clipping bounds and translated textures match. Geometry and visibility still run. The guest draws masked walls, sprites, weapon, HUD and presentation for each frame.

### Limits and costs

The one-entry cache records a stationary view after a repeated camera key. It checks display mode, callbacks, level, camera, lighting and texture inputs. A mismatch draws the deferred prefix in order using texture IDs. Oversize lists fall back to ordinary drawing. A capture requires 168 covered rows per logical column under the engine's disjoint opaque clipping rules. The snapshot covers 320 × 168 bytes, leaving the status bar untouched. It assumes the pinned low-detail viewport layout, immutable WAD data and color tables, and stable mappings during a frame.

The guest recorded 98 and 64 background hits respectively, including warm-up. The benefit depends on how long the camera stays still. The new executable adds 3,680 bytes and BSS increases by 104,732 bytes, including room for up to 512 commands and 96 plane records. The interpreter models cache behavior, but the memory budget and speed on an 80960RS card remain untested.

## Verification and reproduction

- Run `./run.sh --frames` with the [local toolchain and inputs](top10.md#verification-and-reproduction). All containers run offline with pulls disabled. The `frames` directory under the printed build path contains the generated assembly, linked binaries, per-frame counters, logs and [raw results](frames.json).
- Both controls reproduced the binaries from [8bf3a63](views.md) byte for byte. The experiment retains the 28 selected game functions and two newlib routines. The optimized GCC control uses GCC 3.3.6 patched3 with `-O2 -funroll-loops`. The two IR960 builds retain the earlier automap optimization.
- Each timed build matched the 3,320 reference frame hashes across four scripts, passed 13,468 kernel checks and passed 30,740 shared linked cases. The new build passed [37 cache and 135 tall-post checks](../experiments/frames/direct.py). The diagnostic build matched all frames on both measured routes.
- The [audit](../experiments/frames/record.py) checks link order, input identity, view numbers, repeated counters and [timer](../experiments/views/profile.py) bounds. Guest instructions repeated exactly across all six trials. FPS divides the selected frame count by total measured host time for those frames within each trial. The [schedule](../experiments/views/time.sh) covers every build ordering with a fresh PyPy process for each route. Host scheduling, JIT compilation, hashing and interpreter overhead affect FPS. All timing samples are retained.
- For comparison with earlier mixed-route measurements, the new engine averaged 177,833 and 286,562 instructions per frame including the automap.
