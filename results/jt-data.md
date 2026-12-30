# JT data-cache optimization and Doom replay

[All studies](../docs/improvements.md#all-studies-in-order) · [Previous IR960](jt-auto.md) · [Measurements](jt-data.json) · [Run offline](../experiments/jt/data/run.sh)

General JT reduced combined data misses by **23.19% on the 640-frame route and 24.60% on the 2,000-frame route** against the previous auto-placed compiler. Median instructions fell by 5,991 and 6,408.5, respectively. General JT adds 672 bytes of code. The specialized Swift + JT renderer already had wide copies and paired stores. Reordering its private data reduced misses by 0.43% and 0.32%, with the same instruction counts and a 20-byte reduction in BSS.

## Preferred layout and regression check

The default [runner](../experiments/jt/data/run.sh) keeps the general JT memory loops (`new`) and uses the original Swift + JT object from `c846262` (`hybrid-auto`). It skips the private data planner and excludes `data` even if an old experimental image exists in the build tree. Automatic instruction placement stays enabled.

In the matched runs below, private data placement reduced host FPS from 82.70 to 81.68 on the short route and from 95.85 to 94.22 on the long route. Unrounded changes were −1.23% and −1.71%. Instruction counts stayed identical. The small cache reduction and 20 bytes saved did not justify changing the preferred layout. Two repetitions provide limited timing evidence. The experimental image remains available for hardware evaluation.

The [regression check](../experiments/jt/data/regression.py) compares two variants in one audited report. It flags a route if median complete-frame instructions increase or median host FPS falls by more than 1%. The timing tolerance is a configurable review threshold. Statistical significance requires more evidence. The runner records the preferred variants and advisory checks in `results.json`. A faster route cannot cancel a slowdown on the other route. The separate command returns 0 for pass, 1 for review and 2 for invalid input.

```sh
# General JT passes both routes in the archived comparison.
python3 experiments/jt/data/regression.py results/jt-data.json cost-auto new
# The experimental layout triggers review on both routes.
python3 experiments/jt/data/regression.py results/jt-data.json hybrid-auto data
```

Append `--fps-tolerance-pct 2` to allow a 2% FPS drop. Keep the same workload, cache model and host conditions when comparing two builds. Recheck flagged timings before drawing conclusions about physical hardware.

## What changed

### Compiler loops

The short training trace attributed about 45,852 write misses per sampled frame to `doom_column_c` and 8,000 read plus 8,000 write misses to `doom_screen_copy` in the previous general JT image. These samples cover twelve views. The full routes below use their own continuous cache history.

The [late JT pass](../jt_data.py) recognizes instruction patterns after register allocation. It has no Doom symbol checks. Two generated routines changed in the general replay.

- A loop making four ordered 8-byte copies per iteration can use two ordered `ldq` and `stq` pairs. Both pointers must be 16-byte aligned, both must advance by 32 and four aligned contiguous local registers must be free. Keeping the store between the two loads preserves a forward dependency at distance 16. An eight-byte overlap falls back to the original instructions.
- Two byte streams writing the same zero-extended byte at consecutive addresses can use a halfword store. A runtime check proves that the first output address is even and the other is one byte higher. The compiler checks all eight store pairs, matching offsets, stable pointers and equal even strides. Multiplying the byte by 257 replicates it in both lanes. The original loop remains available to other layouts. Short tails retain their original code.

These decisions apply under `--jt`. Wider accesses reduce the number of modeled requests. They can still transfer the same number of bytes, and the multiply can add latency on real silicon. Text growth also moves data, so changes in data reads cannot all be attributed to the copy instructions. The [code planner](../tools/cache_order.py) runs again after recompilation with the same training intervals and search budget as before.

### Private renderer data

The [data planner](../tools/data_order.py) tests 1,800 deterministic swaps and insertions using the recorded address stream. It models the 4 KiB direct-mapped cache with 256 lines, 16 bytes per line, word validity and no write allocation. It minimizes total misses, breaking ties by read misses then span. It never accepts a larger region than the original.

The [renderer integration](../experiments/jt/data/banks.py) reorders 43 private zero-initialized objects with their required alignments. All addresses outside that region stay fixed in the model. The replay verifies actual linker addresses and confirms the same per-frame instructions, renderer instructions and instruction misses. The planner uses no absolute Doom addresses. The list of movable objects is specific to the reviewed image. Applying it to shared memory, hardware registers, linker-defined interfaces or buffers whose owners depend on fixed addresses would need separate evidence.

Training uses frames 9–12, 300–303 and 560–563 from the 640-frame route. The solver concatenates the intervals with an initial cold cache. The long route contributes no trace to either new decision. Earlier Swift work used both routes. A separate [Python replay](../experiments/jt/data/record.py) checks the initial read and write counts against the [C++ solver](../tools/data_order.cpp). The data plan records the scores as read misses, write misses and bytes.

## Results

The v20 offline engine uses the same base and 30 substitutions. GCC is the pinned i960 GCC 3.3.6 patched3 toolchain. The two unrolled configurations enable `-funroll-loops`. Previous JT and previous Swift + JT use the automatic instruction placements from `c846262`. Swift + JT includes workload-specific algorithms and tables. Compare each new image against its own previous version to isolate the changes.

Instructions are medians per complete 3D frame. Misses are arithmetic means per complete 3D frame, rounded independently. Data totals are computed before rounding. FPS is host emulator throughput over those same selected frames, including engine work outside rendering. Each process skips eight warm-ups. Each FPS is the median of two processes, each measured as selected frames divided by summed frame times. The JSON includes both trials, full-window throughput and renderer-only counters.

<!-- tables -->

### 640 frames, 413 complete views

| Build | Text bytes | Linked bytes | Median instructions | I misses | D read | D write | FPS |
|---|---:|---:|---:|---:|---:|---:|---:|
| GCC -O2 | 386,064 | 832,720 | 788,214 | 2,706 | 39,483 | 76,065 | 48.45 |
| GCC -O2 unrolled | 389,632 | 836,288 | 701,602 | 3,035 | 40,056 | 76,094 | 49.12 |
| GCC -O3 unrolled | 389,664 | 836,320 | 691,459 | 3,114 | 39,725 | 76,082 | 51.16 |
| Previous JT | 387,200 | 833,856 | 650,107 | 1,849 | 40,288 | 72,444 | 53.98 |
| JT with data loops | 387,872 | 834,528 | 644,116 | 1,839 | 36,766 | 49,825 | 54.15 |
| Previous Swift + JT | 514,912 | 2,617,652 | 316,014 | 2,432 | 35,646 | 40,892 | 82.70 |
| Swift + JT with data placement | 514,912 | 2,617,632 | 316,014 | 2,432 | 35,350 | 40,862 | 81.68 |

### 2,000 frames, 750 complete views

| Build | Text bytes | Linked bytes | Median instructions | I misses | D read | D write | FPS |
|---|---:|---:|---:|---:|---:|---:|---:|
| GCC -O2 | 386,064 | 832,720 | 765,281.5 | 2,769 | 36,230 | 77,032 | 51.56 |
| GCC -O2 unrolled | 389,632 | 836,288 | 692,174.5 | 2,992 | 36,304 | 77,032 | 55.19 |
| GCC -O3 unrolled | 389,664 | 836,320 | 678,211 | 3,069 | 36,116 | 76,982 | 56.78 |
| Previous JT | 387,200 | 833,856 | 632,452.5 | 1,736 | 36,989 | 72,537 | 58.94 |
| JT with data loops | 387,872 | 834,528 | 626,044 | 1,727 | 33,635 | 48,950 | 60.77 |
| Previous Swift + JT | 514,912 | 2,617,652 | 324,573 | 2,281 | 32,173 | 38,639 | 95.85 |
| Swift + JT with data placement | 514,912 | 2,617,632 | 324,573 | 2,281 | 31,970 | 38,612 | 94.22 |

## Reproduction and limits

Keep the [previous build tree](jt-auto.md#offline-reproduction), including its cross tools, `jtauto/`, `jtcost/`, `jtbench/`, `six/` and referenced input objects. The driver needs a little-endian host, C++17, Python 3, PyPy and the cached cross-toolchain image. From the repository root run

```sh
python3 -m unittest discover -s tests
# Default comparison of six images
bash experiments/jt/data/run.sh "$DOOM_BUILD"

# Include the seventh image to reproduce the archived comparison
bash experiments/jt/data/run.sh "$DOOM_BUILD" --experimental-data-placement
```

Each invocation writes `jtdata/results.json`. The [archived seven-image report](jt-data.json) remains available separately. The [audit](../experiments/jt/data/record.py) checks the pinned WAD, all frame hashes, view selection, control images and counters, linked layout and repeated measurements. The [direct suite](../experiments/engine/check.py) runs 13,468 cases. [Additional guard cases](../experiments/jt/data/guards.py) exercise 18 overlapping copies and 252 combinations of column alignment, separation, clamping and tail length.

Timing runs use fresh uninstrumented emulator processes with cache counting enabled. The second pass reverses the order of the seven images. An initial run during development was excluded. The first plain and unrolled GCC -O2 pair was repeated separately because another compiler was building on the host. The reported samples exclude the overlapping runs. Host process timing can vary. The functional model counts events and guest instructions without modeling physical cache latency, bus contention or display transport. No hardware FPS or physical memory-bandwidth claim follows from these runs.
