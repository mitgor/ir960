# Doom instruction-cache trials under 300,000 instructions

[All studies](../docs/improvements.md) · [Previous IR960](jt-next.md) · [Cache reference](jt-compact.md) · [Measurements](jt-icache.json) · [Offline runner](../experiments/jt/icache/run.sh)

**Keep IR960 at `dae49b0`.** Three experimental builds brought mean instruction misses below the earlier compact build on both routes and kept both instruction medians below 300,000. Each lost median emulator FPS on both routes. The instruction-cache regression remains open in the preferred renderer.

## Results

The [selection rule](../experiments/jt/icache/record.py) applies to each route separately. Require a complete 3D median below 300,000 instructions, total instruction misses no higher than either reference for the same frames, and median FPS at least as high as the previous build in the same comparison. Compare unrounded values. No speed gain on one route can offset a loss on the other.

The compact reference `a0fb296` recorded 960,837 and 1,632,287 instruction misses, or 2,326 and 2,176 per complete frame. The preferred renderer increased these means by 6.66% and 6.62%. The compact counters come from the [archived run](jt-compact.json). All timings below are fresh.

### Initial comparison

| Script | Build | Median instructions | Below 300k | I misses | D misses | Median FPS | FPS by trial |
|---|---|---:|---:|---:|---:|---:|---|
| 640 | GCC -O3 unrolled | 691,459 | 0/413 | 3,114 | 115,807 | 50.95 | 49.78 / 50.95 / 53.98 |
| 640 | Previous IR960 | 291,222 | 218/413 | 2,481 | 74,730 | 92.59 | 88.01 / 93.28 / 92.59 |
| 640 | Tag | 291,907 | 217/413 | 2,311 | 74,903 | 91.19 | 84.21 / 91.20 / 91.19 |
| 640 | Local calls | 291,907 | 217/413 | 2,324 | 74,839 | 88.47 | 84.93 / 88.47 / 92.21 |
| 2,000 | GCC -O3 unrolled | 678,211 | 0/750 | 3,069 | 113,098 | 56.12 | 55.72 / 56.12 / 59.88 |
| 2,000 | Previous IR960 | 299,481 | 376/750 | 2,321 | 69,347 | 108.13 | 99.47 / 108.13 / 109.15 |
| 2,000 | Tag | 299,870 | 376/750 | 2,144 | 69,440 | 107.12 | 100.98 / 107.73 / 107.12 |
| 2,000 | Local calls | 299,870 | 376/750 | 2,171 | 69,383 | 101.69 | 98.36 / 101.69 / 107.81 |

### Direct-return follow-up

After rejecting both initial variants, we timed the direct-return version against the previous IR960 again in four balanced rounds. GCC ran in the initial comparison only. Keep the two sets of control timings separate.

| Script | Build | Median instructions | Below 300k | I misses | D misses | Median FPS | FPS by trial |
|---|---|---:|---:|---:|---:|---:|---|
| 640 | Previous IR960 | 291,222 | 218/413 | 2,481 | 74,730 | 92.79 | 92.91 / 92.98 / 91.96 / 92.68 |
| 640 | Direct return | 291,876 | 217/413 | 2,312 | 74,900 | 91.69 | 91.71 / 91.51 / 92.02 / 91.66 |
| 2,000 | Previous IR960 | 299,481 | 376/750 | 2,321 | 69,347 | 108.94 | 109.08 / 108.82 / 109.05 / 107.95 |
| 2,000 | Direct return | 299,580 | 376/750 | 2,144 | 69,440 | 107.56 | 107.52 / 107.60 / 107.44 / 107.95 |

The direct-return build reduced I misses by **6.84% and 7.60%**. Median FPS fell **1.19% and 1.26%**. Median instructions rose by 654 and 99, and D misses rose by 0.23% and 0.13%. The image saved 4,448 text bytes. Text sizes were 500,608 bytes for previous IR960, 496,160 for tag and direct return, 496,128 for local calls and 389,664 for GCC. The long-route median hides a narrow margin. Only 376 of 750 frames cleared the target in each of the timed IR960 builds.

### Measurement

The emulator replayed the pinned Freedoom WAD with the same two input scripts. After eight warm-up frames, we selected every frame calling `R_RenderPlayerView`. We charged the entire frame, including game logic, HUD and presentation. I and D are modeled misses per selected frame, averaged over that route. D combines reads and writes before rounding. The model uses a 16 KiB two-way instruction cache and a 4 KiB direct-mapped data cache, both with 16-byte lines.

Each rate divides the selected frame count by total selected host time, including frame hashing. Each trial starts a fresh arm64 PyPy 8.1.1 process. The [first comparison](../experiments/jt/icache/time.sh) varied build order over three rounds. The [follow-up](../experiments/jt/icache/paired.sh) ran the candidate first, second, second and first. Host load affects these small samples. The FPS rule is a conservative selection criterion. These measurements do not establish physical i960 timing or statistical significance. Both scripts were used during development.

GCC is patched i960 GCC 3.3.6 with `-O3 -funroll-loops`. We replayed its archived object and checked both control images and their deterministic counters against [the previous study](jt-next.json). IR960 uses the same mixed 30-object v20 build. The changes are [private late assembly transformations](../experiments/jt/icache/lower.py) for this engine and image layout. Compiler defaults and the preferred Doom build are unchanged.

## What to avoid repeating

- **Shortening strips alone.** An early screening run reached 301,110.5 instructions on the long route. The extra strip transitions consumed the previous build’s 519-instruction margin.
- **Tag.** Use 36 lit and 32 raw wall rows in place of 52 and 44. Share an 80-pixel shaded span, an eight-pixel cold loop and a common sprite clipping path. Keep the segment and line in local registers, combine wall flags and clip copies, and address 33 wall fields relative to one base. Validate every offset and base alignment against the linked map. Move the empty ray check out of each span by retagging empty entries when the view angle collides. This combination lost 1.51% and 0.93% FPS.
- **Local calls.** Shorten calls only to local labels, change the rare tag branch and use a separate placement. Converting external calls can exceed the relative branch range. This combination lost 4.45% and 5.96% FPS. The measurements do not isolate the effect of any single change.
- **Direct return.** Reuse the tag layout, return directly after the last strip and keep the short sprite source in `g1`. Reusing `g0` for that address in an earlier prototype broke frame hashes because the clipped fallback still needs the texture midpoint. The corrected version passed correctness checks and failed the FPS rule.
- **Rebasing wall stores every 13 rows.** A 39-row loop with short store displacements reached 300,113.5 instructions on the long route. Using a single base change with 36/32 rows gave 299,995.5 and 105.51 FPS there. Restoring surrounding code positions with 39/39 rows yielded 2,328 I misses per short-route frame and 90.01 FPS. These were single screening runs, excluded from the repeated comparisons.

## Reproduction and checks

Use the [previous study’s offline prerequisites](jt-next.md) and its archived Doom directory. The runner needs the local toolchain image, retained object tree, pinned WAD and sibling i960 profiler. It creates a new directory under `build/`. The container uses disabled networking and never pulls an image.

```sh
bash experiments/jt/icache/run.sh "$DOOM_BUILD"
```

The runner rebuilds previous IR960 and replays the saved [tag](../experiments/jt/icache/tag.rsp) and [local](../experiments/jt/icache/local.rsp) link orders. The orders came from six search starts over twelve short-route views. Direct return reuses the tag order. The JSON contains the follow-up at the top level and the first comparison under `initial`. The control key is `next` and the direct-return key is `fall`. Each comparison records its own pass flags and selection. No selection automatically changes the compiler.

All 2,640 frame hashes per build per round matched the reference, with identical selected frame IDs and repeatable counters. All three candidate objects reproduced byte for byte. Each passed 30,634 renderer checks, 106 extra cases, private cache checks, 5,881 earlier differential cases and 577 redirect tests. The [new probes](../experiments/jt/icache/probes.py) compared all 160 span widths including angle collisions, checked empty ray tags and compared 128 guarded clip-copy cases against previous IR960.
