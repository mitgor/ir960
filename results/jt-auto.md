# Automatic JT cache placement on both Doom routes

[All studies](../docs/improvements.md#all-studies-in-order) · [Previous manual layouts](jt-cost.md) · [Orders, hashes and measurements](jt-auto.json) · [Planner](../tools/cache_order.py)

Automatic link order reduced general JT instruction misses by **36.0% and 39.7%** against the hand layouts. On the specialized Swift + JT code it came within 0.07% and 0.28% of the manual results, with the hand layouts ahead on both routes. Each automatic image saves the 32 padding bytes used by the hand layout. Placement preserves the guest instruction counts.

## Measurements

These are complete 3D frames after eight warm-ups in the offline v20 replay. Each row gives median instructions, mean instruction and combined data read/write misses per selected frame, and host emulator FPS. Both passes used fresh PyPy processes with the second pass in reverse build order. For each pass, FPS divides the selected frame count by total elapsed time for those frames. Tables show the median of two passes. The [data](jt-auto.json) include both timings, full-window results, renderer counters and separate data read and write counts.

### 640 frames, 413 complete views

| Build | Median instructions | I misses | D misses | FPS |
|---|---:|---:|---:|---:|
| JT ordinary | 650,107 | 3,248 | 112,732 | 51.58 |
| JT manual | 650,107 | 2,891 | 113,373 | 50.97 |
| JT automatic | 650,107 | 1,849 | 112,732 | 52.79 |
| Swift + JT ordinary | 316,014 | 2,643 | 76,562 | 80.01 |
| Swift + JT manual | 316,014 | 2,430 | 76,408 | 81.20 |
| Swift + JT automatic | 316,014 | 2,432 | 76,538 | 81.40 |

### 2,000 frames, 750 complete views

| Build | Median instructions | I misses | D misses | FPS |
|---|---:|---:|---:|---:|
| JT ordinary | 632,452.5 | 3,274 | 109,526 | 57.19 |
| JT manual | 632,452.5 | 2,878 | 109,739 | 56.95 |
| JT automatic | 632,452.5 | 1,736 | 109,526 | 58.85 |
| Swift + JT ordinary | 324,573 | 2,512 | 70,826 | 92.42 |
| Swift + JT manual | 324,573 | 2,275 | 70,706 | 93.98 |
| Swift + JT automatic | 324,573 | 2,281 | 70,812 | 95.62 |

| Build | Ordinary and automatic text | Ordinary and automatic linked span | Manual text | Manual linked span |
|---|---:|---:|---:|---:|
| JT | 387,200 | 833,856 | 387,232 | 833,888 |
| Swift + JT | 514,912 | 2,617,652 | 514,944 | 2,617,684 |

Sizes are bytes through the indicated section, with the linked span ending after BSS and excluding dynamic heap. Relative to ordinary order, automatic placement lowers instruction misses by 43.1% and 47.0% for JT and by 8.0% and 9.2% for Swift + JT. The planner only scores instruction fetches. Swift + JT automatic has slightly more data misses than manual. Placement alone cannot lower the specialized medians further.

Host activity included other local builds and checks during part of the replay session. Two repetitions provide a rough throughput comparison. For example, the long Swift + JT automatic trials ran at 93.35 and 97.89 FPS. The functional cache counters give no physical cycle or hardware FPS estimate.

## How the order is chosen

1. [Collect line transitions](../experiments/jt/auto/trace.py) from each ordinary image in an untimed short replay. Record frames 9–12, 300–303 and 560–563. The planner never uses the 2,000-frame route. Earlier renderer specialization and manual layout work used both routes.
2. Read GNU ld's relocatable link map and check section sizes and alignment against the input i960 ELF objects. The [solver](../tools/cache_order.cpp) fixes the first input, relocates each referenced line according to candidate object offsets and models the emulator's 16 KiB, 512-set, two-way LRU instruction cache with 16-byte lines.
3. Starting at the original order, try 2,400 seeded swaps and insertions. Reject text growth. Prefer fewer misses and break ties by shorter span. No Doom symbols or object order are built into the search. This is a local search with no guarantee of optimality.
4. [Relink](../experiments/jt/auto/link.sh) using the emitted response file. [Check](../experiments/jt/auto/record.py) actual offsets, input order, linked text, control image hashes and counters, every output frame hash, selected view indices and instruction counts. The timed emulator has no tracing hook.

Training uses one initially empty cache across concatenated intervals. Its scores (43,840 → 23,228 for JT and 34,827 → 31,207 for Swift + JT) are estimates. Timed runs preserve cache history across the full route. Data events use the existing 4 KiB direct-mapped model with word validity and no write allocation.

## Offline reproduction

Retain the [prior builds](jt-cost.md#verification-and-reproduction) from `87ebb5f`, including `six/`, `jtbench/`, `jtcost/` and their referenced input objects. Use a little-endian host with Python 3, C++17, PyPy and the cached cross-toolchain image. From the repository root run

```sh
python3 -m unittest discover -s tests
bash experiments/jt/auto/run.sh "$DOOM_BUILD"
```

The runner writes `jtauto/results.json` in the build tree. To generate only the linker order from an existing trace, use the [standalone placement instructions](../docs/compiler.md#automatic-jt-link-order).
