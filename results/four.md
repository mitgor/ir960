# Four Doom renderer optimizations on the i960 emulator

[All studies](../docs/improvements.md#all-studies-in-order) · [Previous · next](next.md) · [Next · six](six.md) · [Raw data](four.json)

The four functions that trailed optimized GCC on the [previous long replay](next.md) now execute fewer instructions on both timed routes. Together their own instructions fell **8.11% on the 2,000-frame route and 8.02% on the 640-frame route** against GCC. They account for a small part of each frame. Including their effect on callees, changing only these four reduced the engine's instructions per frame by **0.34% and 0.32%**.

## Emulator FPS

The [offline run](four.json) used the v20 engine and Freedoom on 2026-12-27. The builds differ in 28 Doom functions and two newlib routines. The rest of the engine uses the same GCC code. The middle row keeps 26 IR960 substitutions fixed and compiles just the four functions below with GCC.

| Compiler for the 30 substitutions | 2,000 instructions/frame | 640 instructions/frame | 2,000 host FPS | 640 host FPS |
|---|---:|---:|---:|---:|
| GCC for all 30 | 389,425.70 | 540,385.22 | 99.53 (97.59–101.32) | 66.32 (60.11–68.04) |
| GCC for four, IR960 for 26 | 351,016.62 | 497,423.89 | 104.65 (95.21–106.70) | 67.76 (52.78–70.75) |
| Tuned IR960 for all 30 | 349,840.24 | 495,808.75 | 105.00 (84.14–107.63) | 70.10 (60.99–71.50) |

Compared with GCC for all 30 substitutions, tuned IR960 executed **10.17% and 8.25% fewer instructions per frame** and recorded **5.50% and 5.69% higher median FPS** on the long and 640-frame routes, respectively.

When only the four functions changed from GCC to IR960, median FPS rose **0.34% and 3.45%**. Timing ranges overlap on both routes. The instruction savings reproduced exactly, while these trials cannot reliably resolve the throughput contribution of the four functions alone.

Each FPS cell shows the median and full range. The [runner](../experiments/next/measure.sh) uses all six build orders on each timed route, in series. After the first three long trials ranged from 84.14 to 107.20 FPS for IR960, we added the other three orders and retained every sample. Each sample starts a fresh PyPy process. A monotonic timer runs from the end of frame eight to the final frame, covering 1,992 or 632 frames. Host callbacks and frame hashing are included. Startup, linking and initialization are excluded. This measures the Mac's functional i960 interpreter. It cannot establish physical 80960RS speed or display delivery FPS.

## Function costs

These are executed instructions after warm-up, excluding callees. Both GCC controls execute identical instruction counts in these four bodies.

| Function | Long GCC | Long IR960 | Change | 640 GCC | 640 IR960 | Change |
|---|---:|---:|---:|---:|---:|---:|
| `R_StoreWallRange` | 9,175,237 | 8,841,689 | −3.64% | 4,417,306 | 4,246,339 | −3.87% |
| `R_DrawSprite` | 6,552,914 | 5,708,092 | −12.89% | 1,879,517 | 1,615,290 | −14.06% |
| `R_DrawPlanes` | 5,667,480 | 4,937,582 | −12.88% | 2,901,340 | 2,526,839 | −12.91% |
| `R_PointToAngle` | 3,684,843 | 3,559,882 | −3.39% | 1,714,037 | 1,648,613 | −3.82% |

The [recorder](../experiments/next/record.py) checks matching entry counts and verifies the remaining instruction difference symbol by symbol. GCC calls `doom_nl_abs` from wall and plane code. FTLC expands the arithmetic inside the renderer. The four bodies saved 2,033,229 instructions on the long replay, with another 310,135 in the helper. On the 640-frame replay those figures were 875,119 and 145,647. All other symbols had identical instruction and entry counts in the matched comparison.

## What changed in IR960

The [compiler passes](../experiments/four/lower.py) run only on the [reviewed FTLC bodies](../experiments/four/reviewed.json). The two passes after register allocation also verify the incoming assembly hash. These assumptions are specific to this engine build. The general CLI and production compiler are unchanged.

- `R_StoreWallRange` reuses sector, draw segment and view values in regions where stores cannot alias the cached globals. It keeps zero and one in free local registers for repeated stores. This removed 395,483 loads compared with the previous IR960 build on the long replay.
- `R_DrawSprite` keeps the sprite's horizontal bounds in locals while walking draw segments. Clipping and masked rendering leave those bounds unchanged. This removed 911,488 loads and put the function 195,529 loads below GCC.
- `R_DrawPlanes` processes four columns per group, folding the column offset into byte load displacements and the outgoing argument. Each column still loads its inputs after the preceding call. The original loop handles the tail. This removed 443,677 branches compared with the previous IR960 build.
- `R_PointToAngle` checks for the zero vector only on the path where `0 <= dx <= dy`. On that path testing `dy == 0` suffices. It removed 240,133 branches while preserving the original slope and angle arithmetic.

## Size and cache model

The tuned image has 387,328 executable bytes, compared with 387,424 previously, 388,224 for the four-function GCC control and 389,632 for the cumulative GCC control. Weak copies of the original bodies remain linked.

| Build | Long instruction misses | Long data read misses | 640 instruction misses | 640 data read misses |
|---|---:|---:|---:|---:|
| GCC for all 30 | 3,269,004 | 54,188,840 | 1,456,212 | 21,436,342 |
| GCC for four | 3,499,379 | 56,268,673 | 1,564,836 | 21,963,952 |
| Tuned IR960 | 3,260,980 | 55,724,974 | 1,467,019 | 21,688,362 |

Modeled misses fell against the matched control on both routes. Data read misses still exceeded the cumulative GCC control and the previous IR960 build on both routes. Address layout affects these counters. Physical timing requires card measurements.

## Reproduce offline

Use `./run.sh --four` with the [local toolchain and inputs](top10.md#verification-and-reproduction). Docker runs with pulling and networking disabled. The `next` subdirectory of the printed build directory contains `four.json`, ELF images, maps, assembly and logs. GCC 3.3.6 patched3 uses [the same flags](../experiments/next/gcc.sh) as before, including `-O2 -funroll-loops -mrp -mold-align`.

The rebuilt GCC control and prior IR960 object matched their recorded SHA-256 values. On the 168-, 512-, 640- and 2,000-frame scripts all three builds matched every reference frame hash, including warm-up. All four functions used fewer instructions on every script. The other six functions in this batch also beat GCC on both timed routes.

The [direct tests](../experiments/four/direct.py) passed 1,351 cases per build across the second batch. They include 225 angle pairs, every plane width from 1 to 320 with varying column data, overlapping masked sprites and two-sided walls. These tests intercept selected callees in private memory. The timed replays execute the linked engine without those hooks.
