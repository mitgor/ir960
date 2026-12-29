# IR960 Doom renderer with a smaller instruction footprint

[All studies](../docs/improvements.md#all-studies-in-order) · [Previous sprint](jt-sprint.md) · [Measurements](jt-compact.json) · [Offline runner](../experiments/jt/compact/run.sh)

**The instruction-cache regression is fixed on both routes.** The 640-frame script reached a median of **298,214** instructions per complete 3D frame. The 2,000-frame script reached **311,357**, still 11,357 above the target. Both scripts also showed fewer data misses.

## Complete 3D frames

The offline emulator replays the pinned Freedoom WAD and both original key scripts. We discard eight warm-up frames and include every subsequent frame calling `R_RenderPlayerView`. A complete frame includes game logic, the 3D view, masked objects, HUD and presentation. The instruction column is the median. I and D are means per selected frame for modeled instruction misses and combined data read and write misses. The model has a 16 KiB two-way instruction cache and a 4 KiB direct-mapped data cache, both with 16-byte lines.

Each build runs the two scripts twice in fresh PyPy processes. The second round reverses build order. Each trial divides selected frames by their total host time including hashing. FPS shows the median of those two rates. Both rates are included to show timing variation. These are host emulator results. Physical board throughput remains unmeasured.

| Route | Build | Instructions | Below 300k | I | D | FPS | Both trials |
|---|---|---:|---:|---:|---:|---:|---:|
| 640 | Compact IR960 | 298,214 | 208/413 | 2,326 | 76,208 | 82.11 | 80.50 / 83.73 |
| 640 | Previous IR960 | 311,295 | 166/413 | 2,868 | 76,814 | 81.97 | 82.08 / 81.86 |
| 640 | Swift + JT | 316,014 | 149/413 | 2,432 | 76,538 | 78.88 | 80.49 / 77.27 |
| 640 | GCC -O3 unrolled | 691,459 | 0/413 | 3,114 | 115,807 | 49.31 | 49.83 / 48.78 |
| 2,000 | Compact IR960 | 311,357 | 353/750 | 2,176 | 70,761 | 98.39 | 99.23 / 97.55 |
| 2,000 | Previous IR960 | 320,489 | 343/750 | 2,688 | 71,026 | 95.96 | 95.97 / 95.95 |
| 2,000 | Swift + JT | 324,573 | 336/750 | 2,281 | 70,812 | 93.31 | 93.73 / 92.88 |
| 2,000 | GCC -O3 unrolled | 678,211 | 0/750 | 3,069 | 113,098 | 54.86 | 55.83 / 53.90 |

The reference compiler is patched i960 GCC 3.3.6 with `-O3 -funroll-loops`. Previous IR960 means the experimental sprint at `3461f2c`. Swift + JT at `8a36e2d` is the pre-regression baseline. The candidate uses the same mixed engine and its existing low-detail renderer conventions. These results apply to the pinned engine and assets. General compiler defaults are unchanged.

| Improvement over previous IR960 | 640 | 2,000 |
|---|---:|---:|
| Median instructions | 4.20% | 2.85% |
| Mean instructions | 3.09% | 3.28% |
| Instruction misses | 18.87% | 19.03% |
| Data misses | 0.79% | 0.37% |
| Frames with fewer instructions | 403/413 | 749/750 |

On the short route the 0.14 FPS gain over previous IR960 is smaller than the variation between trials. On the long route both candidate trials beat both previous trials, with a median gain of 2.43 FPS.

Compared with pre-regression Swift + JT, instruction misses fell 4.32% and 4.60%. Data misses fell 0.43% and 0.07%. The latter is a small change. The new image contains 496,256 text bytes and spans 2,598,996 bytes through BSS, both down 11,968 bytes from sprint. The corresponding GCC sizes are 389,664 and 836,320 bytes. The IR960 build retains large shading caches. The linked span excludes the dynamic heap.

The short route cleared the target by 1,786 instructions. Frame 316 was the median. On the long route the two middle frames were 1,957 and 1,961 at 311,315 and 311,399 instructions. Their renderer intervals alone took 273,075 and 273,879 instructions. The remaining work is substantial. Only 353 of the 750 long-route frames finished below 300,000.

## Changes and checks

- [Strip generation](../experiments/jt/compact/lower.py) limits the repeated wall loops to 36 pixels, unit-stride posts to 16, vertical spans to 32 and general shaded spans to 48. Cold spans reuse the existing loop. Magnified wall and sprite draws share one store sequence for runs up to the full 200-row screen height. A remaining-height check bounds the jump table.
- Sprite drawing checks the low-detail mode once per sprite and uses aligned loads for patch offsets when possible. The byte-load fallback handles misaligned patches. Intermediate hidden posts skip work, but the last post publishes both clipping limits. A rejected prototype missed three frame hashes by failing to restore the current X coordinate on a clipping fallback.
- [Wall lowering](../experiments/jt/compact/walls.py) specializes lower-only segments and masked openings. It uses extended division for nonnegative wall scaling and keeps signed helpers for exceptional inputs. A masked segment can reuse the last positive texture lump base inside a single low-detail pass. Composite or different sources require another lookup.
- [Geometry lowering](../experiments/jt/compact/geometry.py) computes the slope index directly from the smaller and larger deltas. Visplane creation shares an aligned clear of the 320-byte top field. The pinned array base and 664-byte stride preserve doubleword alignment.
- The [link-order tool](../tools/cache_order.py) now supports multiple deterministic starting seeds. The default remains one. Six 2,400-iteration searches on twelve short-route views selected seed 963, with 29,783 predicted instruction misses compared with 42,495 in input order. Those are training scores. The table above measures the actual linked image over both full routes. Both routes were used during development.

The [build](../experiments/jt/compact/build.sh) weakens six existing symbols in a private copy of the archived control object. The specialized routines replace those entries at link time. The old code still counts toward image size. The [audit](../experiments/jt/compact/record.py) checks their linked addresses, the archived control hashes and deterministic counters, every output frame and the identities of the selected frames across builds and trials.

The linked Swift suite passed 30,634 renderer checks, 106 additional cases and its private probes. The [new checks](../experiments/jt/compact/probes.py) include 569 column and queue cases, 1,600 scales, 144 sprites, 1,024 distances, 256 plane cases, 288 masked ranges and 2,000 magnified columns. The comparisons use complete guarded framebuffers where applicable.

## Offline reproduction

Use the [previous study's](jt-sprint.md) retained Doom directory, pinned WAD, emulator and toolchain. Run from the repository root with the preloaded toolchain image available.

```sh
bash experiments/jt/compact/run.sh "$doom_workspace"
```

The runner rebuilds sprint and the candidate in separate directories, replays the controls, verifies the linked binaries and writes `results.json` in the printed build directory. Timing varies with host load.
