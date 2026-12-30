# Doom cache placement and the cost of shorter loops

[All studies](../docs/improvements.md) · [Raw measurements](jt-balance.json) · [Control](jt-wide.md) · [Offline runner](../experiments/jt/icache/run-balance.sh)

**Keep the shared-table renderer from `76b015f`.** The experimental layout closed the instruction-cache gap and reduced data misses on both primary routes. Both complete-frame medians stayed below 300,000 instructions. The candidate failed the requirement that median emulator FPS hold steady or improve on each route.

## Matched replays

| Script | Build | Median instructions | Below 300k | I misses | D misses | Median FPS | All FPS trials |
|---|---|---:|---:|---:|---:|---:|---|
| 640 | IR960 shared table | 290,081 | 219/413 | 2,418 | 74,812 | 56.22 | 54.63 / 57.80 / 58.39 / 28.11 |
| 640 | Candidate | 292,725 | 218/413 | 2,311 | 74,563 | 51.21 | 61.68 / 63.45 / 40.73 / 25.21 |
| 2,000 | IR960 shared table | 297,515 | 390/750 | 2,266 | 69,641 | 55.08 | 66.53 / 59.30 / 50.86 / 31.73 |
| 2,000 | Candidate | 298,842 | 382/750 | 2,160 | 69,101 | 50.39 | 67.27 / 74.34 / 33.51 / 27.83 |
| 512 | IR960 shared table | 282,815.5 | 190/356 | 2,292 | 67,402 | 26.19 | 21.73 / 30.65 |
| 512 | Candidate | 284,208 | 190/356 | 2,209 | 67,095 | 25.94 | 25.35 / 26.54 |

Relative to the shared-table control, instruction misses fell 4.41% and 4.65%, reaching 0.66% and 0.74% below the [older compact reference](jt-icache.md). Data misses fell 0.33% and 0.78%. Median instructions increased by 2,644 and 1,327. The long route has only 1,158 instructions of headroom. Percentages use unrounded counts.

Median FPS fell 8.91% and 8.52%. On both scripts the candidate won the first two pairs and lost the last two. Both builds slowed substantially during the session. This spread makes it hard to attribute the timing difference to the changes. Keep the candidate experimental and repeat on an idle host before reconsidering it. A useful next test would isolate data padding on the existing shared-table renderer, avoiding the extra loop instructions.

The separate 512-frame script also showed fewer instruction and data misses (3.60% and 0.46%) and a sub-300,000 median. The candidate won one of two timing pairs. Its median FPS was 0.96% lower.

Both objects rebuilt byte for byte. All three scripts matched the archived input and frame hashes. Linked checks included 30,634 renderer cases, every vertical span width from 1 through 160 and 225 two-sided wall height combinations.

## Code and data layout

The [Doom-specific passes](../experiments/jt/icache/balance.py) build on the mixed 30-object v20 renderer. They reduce both wall loops to 28 rows and the shaded span to 80 pixels. Vertical and unshaded spans share a table with two entry addresses for each width from 1 to 160. Both execute a partial eight-pixel group followed by full groups. The vertical loop compares its destination with the right edge, freeing the fourth table word for the unshaded branch target. Two-sided wall setup keeps four sector heights in registers and writes the combined silhouette flags once.

The [instruction placement search](../tools/cache_order.py) used six starts and twelve views from the 640-frame script. Seed 965 reduced the modeled training count from 37,331 to 29,191 misses. The runner replays the [saved link order](../experiments/jt/icache/balance.rsp). Early full-script screening explored 36/32-row walls with 16-pixel groups. That version averaged 2,351 and 2,186 instruction misses, above the compact reference on both scripts. The 28-row version with eight-pixel groups and the original wall flags reached 2,321 and 2,147 but increased short-route data misses.

The [data placement tool](../tools/data_order.py) replays the same twelve views' memory references at all 256 possible 16-byte offsets within a 4 KiB cache period. It shifts the contiguous data and BSS range while keeping code, stack and heap addresses fixed. The tool minimizes modeled total read and write misses, breaking ties in favor of less padding. The best offset was 2,336 bytes. The training count dropped from 1,064,807 to 1,058,441. This is a trace prediction. The full-route results above come from the linked emulator images.

Before padding, the register and loop changes averaged 74,856 and 69,412 data misses per complete frame. Padding brought both below the shared-table control. The text section includes inline tables and padding. It fell from 499,696 to 498,496 bytes, a net saving of 1,200 bytes. The padding adds no executed instructions.

## Offline reproduction

Use the [previous study’s prerequisites](jt-wide.md) and its archived Doom directory. The [runner](../experiments/jt/icache/run-balance.sh) creates an isolated build directory, rebuilds both variants, profiles the unpadded candidate, selects the data offset and replays all three scripts. Docker uses the local image with networking disabled.

```sh
bash experiments/jt/icache/run-balance.sh "$DOOM_BUILD"
```

All replays use the same pinned Freedoom WAD and profiler. Discard eight warm-up frames, then include all frames calling `R_RenderPlayerView`. Charge the whole frame including game logic, HUD and presentation. I and D are mean misses per selected frame. D sums reads and writes before rounding. The modeled caches use 16-byte lines, a 16 KiB two-way instruction cache and a 4 KiB direct-mapped data cache.

Each FPS sample divides the selected frame count by total selected host time, including frame hashing. The [four rounds](../experiments/jt/icache/balance-time.sh) each use fresh PyPy processes. The candidate runs first in rounds one and four and second in rounds two and three. The [additional script](../experiments/tune/route.txt) uses two rounds in opposite order. It was excluded from placement training and selection. These timings describe this emulator session. Physical 80960RS speed remains unmeasured.
