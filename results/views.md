# IR960 3D rendering on the i960 emulator

[All studies](../docs/improvements.md#all-studies-in-order) · [Previous · pairs](pairs.md) · [Next · frames](frames.md) · [Raw data](views.json)

IR960 averaged **356,311 guest instructions per rendered view** on the long route and **390,038** on the short route. Both means and both medians were below 400,000. Individual views still reached 655,124 and 638,551 instructions, respectively.

## Renderer only

The 2,000-frame script produced 750 measured 3D views and the 640-frame script produced 413. Both exclude eight warm-up frames and all automap frames. FPS cells give the median and full range of six trials per build and route.

| Build | Long instructions/view | Long FPS | Short instructions/view | Short FPS |
|---|---:|---:|---:|---:|
| New IR960 | 356,310.69 | 94.11 (69.54–97.11) | 390,038.42 | 80.78 (65.30–85.67) |
| [Previous IR960](pairs.md) (f5845ca) | 381,062.83 | 85.08 (78.58–90.85) | 415,717.54 | 78.78 (60.76–79.82) |
| Optimized GCC | 581,780.26 | 62.44 (49.39–65.87) | 627,845.95 | 54.89 (39.55–60.68) |

| Route | Compared with | Fewer instructions | Median FPS change | Rounds faster |
|---|---|---:|---:|---:|
| 2,000 | [Previous IR960](pairs.md) (f5845ca) | 6.50% | +10.62% | 5/6 |
| 2,000 | Optimized GCC | 38.76% | +50.73% | 6/6 |
| 640 | [Previous IR960](pairs.md) (f5845ca) | 6.18% | +2.54% | 5/6 |
| 640 | Optimized GCC | 37.88% | +47.15% | 6/6 |

The new renderer finished below 400,000 instructions on 378 of 750 views on the long route and 228 of 413 on the short one. The respective medians were 399,137 and 395,791. The mean is sensitive to inexpensive scenes.

### Renderer FPS by round

| Round | Long IR960 | Long previous | Long GCC | Short IR960 | Short previous | Short GCC |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 92.54 | 84.27 | 65.87 | 70.22 | 78.58 | 56.19 |
| 2 | 69.54 | 78.58 | 49.39 | 65.30 | 60.76 | 39.55 |
| 3 | 91.57 | 84.08 | 58.31 | 77.90 | 70.20 | 59.67 |
| 4 | 95.92 | 85.89 | 63.22 | 83.65 | 78.98 | 49.48 |
| 5 | 97.11 | 89.60 | 61.66 | 85.04 | 79.71 | 53.60 |
| 6 | 95.69 | 90.85 | 65.42 | 85.67 | 79.82 | 60.68 |

The new build was faster than previous IR960 in five rounds on each route. The short route’s 2.54% median gain is small relative to the spread of host timings. All samples are included.

## Complete frames with a 3D view

These figures use the same frame numbers and include game logic, HUD, presentation and frame hashing in the host timing. Host callbacks and hashing add no guest instructions.

| Build | Long instructions/view | Long FPS | Short instructions/view | Short FPS |
|---|---:|---:|---:|---:|
| New IR960 | 397,020.49 | 81.13 (60.05–83.72) | 435,547.54 | 68.51 (55.00–72.94) |
| [Previous IR960](pairs.md) (f5845ca) | 421,772.63 | 73.88 (68.15–78.94) | 461,226.67 | 67.55 (51.76–68.54) |
| Optimized GCC | 646,208.00 | 53.45 (42.48–56.61) | 697,543.99 | 46.53 (33.48–51.82) |

The short route still needs about **35,548 fewer instructions per complete 3D frame** to bring that average under 400,000. Including automap frames gives mixed averages of 189,401 and 312,431 for the new build.

## Six changes

The [opt-in late passes](../experiments/views/lower.py) specialize seven functions. The [input checks](../experiments/views/reviewed.json) pin the baseline image, input schedules and two inlined callees. They depend on the v20 callbacks preserving wall accumulators, sprite scale, clipping inputs and post data.

1. Keep wall fractions and scale in local registers and reuse clipping loads. Check every texture flag before taking the call-free segment loop, which writes the final accumulators at exit.
2. Return immediately inside `R_MakeSpans` on identical span boundaries. Move four arguments together for real transitions.
3. Reuse scale and clipping limits across sprite posts in `R_DrawMaskedColumn`, publishing the clipped endpoints before drawing.
4. Use scaled column indexing and end pointers for both eight-row loops. A checked nonnegative step and bounded height make the last valid sample sufficient for a positive post. The fallback retains scalar clamps.
5. Inline `SlopeDiv` at all eight octants of `R_PointToAngle`. Test the shifted denominator for the small-divisor case and keep the original saturation.
6. Reuse an existing composite texture pointer in `R_GetColumn`. Inline valid zone tag changes in `W_CacheLumpNum`, retaining the original error and allocation paths.

The emulator counts give the following savings relative to previous IR960. Phase totals include nested calls.

| Instructions saved per 3D view | Long | Short |
|---|---:|---:|
| BSP traversal and walls | 15,094 | 13,242 |
| Planes | 4,218 | 4,240 |
| Masked geometry and sprites | 5,440 | 8,197 |

The executable grew by 320 bytes. Modeled instruction-cache misses during rendering fell by 14.05% and 13.46%. Modeled data-read misses changed by −0.24% and +0.41%.

## Measurement and verification

- The [timer](../experiments/views/profile.py) uses the offline interpreter's existing phase callbacks. It starts at entry to `R_RenderPlayerView` and ends at the first `NetUpdate` after the masked pass. Renderer FPS divides the number of views by the sum of their measured host intervals. Complete frame FPS uses successive frame boundaries for those same views. Neither calculation uses a modeled clock rate.
- Each [round](../experiments/views/time.sh) runs each build in a fresh PyPy process for each route. All six build orders are covered. Linking, process startup and the first eight frames are excluded. Interpreter JIT compilation during the measured interval, cache simulation, callbacks and host scheduling can affect FPS. No physical card timing was measured.
- Both controls reproduced the previous binaries byte for byte. The pinned v20 engine uses 28 game and two newlib substitutions with the rest compiled by GCC. The optimized control uses patched GCC 3.3.6 with `-O2 -funroll-loops`. The two IR960 builds retain the same automap cache.
- Each build passed 13,468 kernel checks and 30,740 linked cases, including [106 additional cases](../experiments/views/direct.py) for span transitions, clipped sprite posts and cache hits with valid and invalid zone headers. All 3,320 reference frame hashes matched per build across the four scripts. Per-frame instruction counts and the selected view numbers repeated exactly.
- The [audit](../experiments/views/record.py) checks link order, binary hashes, input identity, replay counters, phase sums and timer bounds. The [raw receipt](views.json) records the view numbers, guest instruction totals, elapsed nanoseconds and all trial rates.

## Reproduce offline

Run `./run.sh --views` from the IR960 repository with the [local toolchain and inputs](top10.md#verification-and-reproduction). All containers use disabled networking and no image pulls. The printed build directory contains a `views` subdirectory with generated assembly, linked binaries, per-frame intervals and `views.json`. The general compiler CLI, Doom sources, interpreter and firmware are unchanged.
