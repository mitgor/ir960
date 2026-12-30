# Automatic data placement on the shared-table Doom renderer

[All studies](../docs/improvements.md) · [Raw measurements](jt-offset.json) · [Previous experiment](jt-balance.md) · [Offline runner](../experiments/jt/icache/run-offset.sh)

**Keep IR960 `76b015f` without padding.** The data shift reduced data misses on both routes and kept instruction counts and instruction misses unchanged. Median elapsed-time FPS rose 14.80% on the short route and fell 0.77% on the long route. The long-route result disqualifies this layout under the no-loss rule.

## Complete 3D frames

| Script | Build | Median instructions | I misses | D misses | Median FPS | CPU ms/frame | CPU share |
|---|---|---:|---:|---:|---:|---:|---:|
| 640 | IR960 | 290,081 | 2,418 | 74,812 | 26.36 | 16.92 | 44.8% |
| 640 | Placed | 290,081 | 2,418 | 74,567 | 30.26 | 16.46 | 49.8% |
| 2,000 | IR960 | 297,515 | 2,266 | 69,641 | 30.99 | 14.12 | 43.7% |
| 2,000 | Placed | 297,515 | 2,266 | 69,124 | 30.75 | 14.08 | 43.3% |

The placed build saved 245 and 517 data misses per frame (0.33% and 0.74%). Both builds had 219 of 413 and 390 of 750 complete frames below 300,000 instructions. CPU time per frame and CPU share are medians across the four runs. Percentages use unrounded counts.

| Script | Build | FPS in trial order | CPU share in trial order |
|---|---|---|---|
| 640 | IR960 | 23.20 / 27.58 / 33.36 / 25.14 | 39.4% / 46.5% / 54.6% / 43.0% |
| 640 | Placed | 22.09 / 27.10 / 33.43 / 39.25 | 37.3% / 45.2% / 54.3% / 61.1% |
| 2,000 | IR960 | 29.98 / 32.00 / 53.00 / 22.62 | 42.6% / 44.9% / 72.5% / 32.8% |
| 2,000 | Placed | 26.67 / 34.83 / 49.03 / 25.65 | 37.9% / 48.6% / 64.6% / 36.4% |

Each build won two pairs on each route. The host had 16 logical CPUs and one-minute load averages from 38.5 to 59.4 at trial starts. The unchanged long-route control ranged from 22.62 to 53.00 FPS as its CPU share varied from 32.8% to 72.5%. Its process CPU time per frame varied much less, from 13.68 to 14.48 ms. Host contention makes both FPS differences inconclusive as estimates of a repeatable speed change.

## Why the same renderer once ran above 80 FPS

The long-route control recorded [83.56 FPS](jt-wide.md) and later [55.08 FPS](jt-balance.md). The corresponding short-route medians were 69.86 and 56.22. The 50.39 FPS figure on the long route was the rejected shorter-loop build. It never replaced the shared-table renderer.

The [original control](jt-sparse.json) and [later rerun](jt-balance.json) have the same executable SHA-256, PyPy version, profiler hashes, WAD, input hashes, warm-up and cache settings. Their complete 3D instruction counts and cache misses match exactly. Only the time fields changed in the complete-frame measurements. Neither session recorded process CPU time, so the exact contribution of scheduling to that historical gap is unknown.

## What moved

The [planner](../tools/data_order.py) captured static and other data references from twelve views in the short route, starting at frames 9, 300 and 560. It scored all 256 positions in a 4 KiB period, using 16-byte increments and breaking ties toward less padding. The best prediction was 1,059,303 combined misses, down from 1,065,419 in the training trace. The longer route contributed no training data.

The [linker step](../experiments/jt/icache/build.sh) appended 2,896 unexecuted bytes at the end of the text section. This moves the start of static data from `0x179ff0` to `0x17ab40` and shifts BSS by the same amount. It costs 2,896 bytes of linked memory. Both builds use the same [30-object order](../experiments/jt/icache/sparse.rsp) and the original shared-table loops. This experiment excludes the shorter wall and span loops and the silhouette changes from the previous trial.

## Idle-host retest

**Pending.** Repeat the data-only experiment from `6348f97` against the shared-table renderer from `76b015f`. Keep the unpadded renderer preferred until a clean comparison passes. The loaded run missed the long-route FPS requirement by 0.77%, and each build won two of four pairs.

1. **Check the host.** Wait for the other emulator jobs and heavy builds to finish. Check `uptime` and Activity Monitor for a few minutes. Look for load settling near this Mac’s idle level and sustained CPU headroom. Keep the same power mode and avoid starting other workloads during the run.
2. **Repeat the full comparison.** Use the [offline prerequisites](jt-compact.md#offline-reproduction) and run the command below from the repository root. The local `build/jt-doom-root` file points to the archived Doom build. On another checkout, set `DOOM_BUILD` to that directory. The runner rebuilds both images and runs all 16 replays. Leave the shorter-loop experiment out of this comparison.

```sh
DOOM_BUILD="${DOOM_BUILD:-$(cat build/jt-doom-root)}"
bash experiments/jt/icache/run-offset.sh "$DOOM_BUILD"
```

3. **Check timing quality before judging FPS.** Open `results.json` in the new `build/offset.*` directory printed by the runner. For each route and build, inspect `host_cpu.trials`. Compare the one-minute load (`load[0]`) and process CPU share (`cpu_to_wall`) across all four pairs. A quiet run should give both builds similar, stable shares near one logical CPU. If competing jobs return or CPU shares swing widely, preserve the run as inconclusive and repeat the entire comparison. Keep every trial.
4. **Verify the same experiment.** Compare both image hashes and `layout.padding` with the [loaded run](jt-offset.json). Expect 2,896 bytes of padding, matching frame hashes, and the same per-frame instructions and instruction misses. The two instruction medians should remain 290,081 and 297,515. Investigate any mismatch before comparing timings.
5. **Decide on each route separately.** Compare `offset` with `sparse` from the same session. Require all four `placement` checks on both routes and top-level `selected` equal to `offset`. Reject any loss of median wall-clock FPS, even if CPU time improves. The historical 83.56 FPS is context only.
6. **Preserve both studies.** Save the new JSON under a dated name such as `results/jt-offset-idle-YYYYMMDD-HHMMSS.json`. Append the date, commit, load and CPU-share ranges, four FPS samples, medians, cache counts and decision here. Keep the loaded results intact and update the [roadmap](../ROADMAP.md) after a clean rerun.

## Measurement and reproduction

The [runner](../experiments/jt/icache/run-offset.sh) uses the pinned Freedoom WAD and local toolchain image. It builds the control, collects its trace, selects one offset, and checks both images offline.

Each of the [four rounds](../experiments/jt/icache/offset-time.sh) runs both images consecutively for each route in fresh PyPy processes. The placed image runs first in rounds one and four and second in rounds two and three. The first eight frames are warm-up. Measure the entire interval of every subsequent frame calling `R_RenderPlayerView`, including game logic, HUD, presentation and frame hashing. This selects 413 and 750 frames per trial. Every replay checks all frame hashes against the saved oracle.

Miss counts are means per selected frame in the 16 KiB two-way instruction and 4 KiB direct-mapped data cache model with 16-byte lines. Data misses include reads and writes. The [audit](../experiments/jt/icache/offset_report.py) checks that instruction counts and instruction misses match frame by frame. The placement decision requires unchanged instruction counts and instruction misses, medians below 300,000 instructions, fewer data misses and no median wall-clock FPS loss on either route. The separate `compact_selected` field preserves the historical instruction-cache target for code changes.

FPS is selected frames divided by their total elapsed seconds in one trial, then summarized by the median of four trials. The optional [CPU timer](../experiments/views/profile.py) samples process time at the same boundaries on both builds. CPU share divides process time by elapsed time, relative to one logical CPU. These timings describe the host emulator. They cannot establish 80960RS hardware speed.
