# Reducing Doom instruction misses with the original loop lengths

[All studies](../docs/improvements.md) · [Earlier cache trials](jt-icache.md) · [Shared-table data](jt-sparse.json) · [Smaller-load data](jt-live.json) · [Offline runner](../experiments/jt/icache/run-live.sh)

**The shared-table build met all three targets relative to IR960 `dae49b0` on both scripts.** Its complete 3D medians were 290,081 and 297,515 instructions. Mean instruction misses fell by 2.56% and 2.37%. Median emulator FPS rose by 0.93% and 3.02%. Keep this version available as an opt-in Doom experiment.

## Shared table

| Route | Build | Median instructions | Below 300k | I misses | D misses | FPS | All FPS trials |
|---|---|---:|---:|---:|---:|---:|---|
| 640 | IR960 control | 291,222 | 218/413 | 2,481 | 74,730 | 69.22 | 67.05 / 67.51 / 71.45 / 70.92 |
| 640 | Shared table | 290,081 | 219/413 | 2,418 | 74,812 | 69.86 | 65.75 / 67.17 / 74.70 / 72.55 |
| 2,000 | IR960 control | 299,481 | 376/750 | 2,321 | 69,347 | 81.11 | 75.82 / 78.43 / 83.79 / 93.25 |
| 2,000 | Shared table | 297,515 | 390/750 | 2,266 | 69,641 | 83.56 | 78.66 / 81.27 / 85.86 / 89.26 |

The long-route margin grew from 519 to 2,485 instructions. Fourteen more complete frames on that route fell below 300,000. The candidate won two of four short-route timing pairs and three of four long-route pairs. The spread in host timings is larger than the median differences. This satisfies the observed median FPS rule, with limited evidence for a repeatable speedup.

Mean data misses rose 0.11% and 0.42%. The extra data misses outweighed the instruction misses saved in total event counts. I misses still exceed the older compact build by 3.93% and 4.10%. A full recovery of the original cache regression and validation on an independent route remain open.

## Rejected smaller loads

| Route | Build | Median instructions | Below 300k | I misses | D misses | FPS | All FPS trials |
|---|---|---:|---:|---:|---:|---:|---|
| 640 | IR960 control | 291,222 | 218/413 | 2,481 | 74,730 | 85.15 | 89.23 / 88.42 / 81.88 / 73.41 |
| 640 | Smaller loads | 290,297 | 219/413 | 2,459 | 74,796 | 83.04 | 87.11 / 79.91 / 83.04 / 83.04 |
| 2,000 | IR960 control | 299,481 | 376/750 | 2,321 | 69,347 | 96.34 | 100.95 / 95.98 / 96.70 / 80.91 |
| 2,000 | Smaller loads | 297,875 | 385/750 | 2,289 | 69,200 | 97.73 | 104.40 / 92.91 / 98.58 / 96.88 |

Skip this combination. The long-route median FPS rose 1.44%, but the short-route median fell 2.48%. Each route must pass on its own.

## What changed

Both candidates preserve the control’s 160-pixel floor loop and 52-row lit and 44-row raw wall loops. The [private assembly passes](../experiments/jt/icache/live.py) keep the sidedef pointer and line flags in local registers across the scale calls. They drop two intermediate wall-offset stores and use the inclusive right endpoint for masked openings. Both sprite paths keep their own loops, use the existing source pointer and bias stores to reach more pixels with short displacements. The earlier wall-field addressing and empty-ray tags remain in the experiment.

- **Smaller loads** (`live`) cut the hot shaded-span table entry from four words to two and read three words at six column dispatch sites. The repeated-pixel path still reads all four. This reduced the text section, which includes inline tables, from 500,608 to 498,400 bytes.
- **Shared table** (`sparse`) kept the original four-word loads. It uses two spare words in the width table to hold a screen offset and the entry address for the unshaded 32-pixel loop. This replaces the per-span calculation of the starting pixel, loop entry and end pointer. The shaded path still uses the other two words. Text was 499,696 bytes.

The variants use different link orders. Each order came from six search starts on twelve short-route views. These measurements compare whole images. They cannot establish the isolated cost of a single instruction or register allocation.

## Method and reproduction

Use the [offline prerequisites](jt-next.md) and archived Doom build. Each command creates a new directory, rebuilds the IR960 control, links a saved candidate order, runs four paired rounds and checks the images. The first and fourth rounds start with the candidate. Each timing uses a fresh PyPy process. The two comparisons were run separately, and the host slowed down between them. Compare each candidate only to its own control. Both scripts were used in development.

```sh
bash experiments/jt/icache/run-live.sh "$DOOM_BUILD" live
bash experiments/jt/icache/run-live.sh "$DOOM_BUILD" sparse
```

As in the [previous study](jt-icache.md), discard the first eight frames and select every subsequent frame calling `R_RenderPlayerView`. Count the full frame, including game logic, HUD and presentation. I and D are mean misses per selected frame. D includes reads and writes. The emulator models a 16 KiB two-way instruction cache and a 4 KiB direct-mapped data cache, both with 16-byte lines. FPS is the median of the four rates. Each rate divides the selected frame count by total selected host time, including frame hashing. Physical i960 timing is unmeasured.

The [report](../experiments/jt/icache/live_report.py) checks for fewer instruction misses, a median below 300,000 instructions and no loss of median FPS on **each** route. The JSON field `both_improved` records this comparison against `dae49b0`. The original `selected` field also requires restoring the [compact renderer](jt-compact.md) miss rate. Neither field automatically changes compiler output.

Both candidate objects rebuilt byte for byte. All 2,640 frame hashes per image per round matched the oracle, with repeatable counters and matching frame IDs. The control image and deterministic counters matched the [archive](jt-next.json). Each candidate passed the previous linked renderer, private cache, differential and redirect checks. The [boundary probes](../experiments/jt/icache/probes.py) compared guarded output for 160 shaded and 160 unshaded widths, checked ray tags and exercised 128 clip-copy cases. The unshaded test resets the heat counter before each call and checks that all four rows used the cold path.
