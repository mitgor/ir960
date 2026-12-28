# The last three functions in the Doom top ten

[All studies](../docs/improvements.md#all-studies-in-order) · [Previous · tune](tune.md) · [Next · next](next.md) · [Raw data](three.json)

On 2026-12-27 the three remaining GCC wins in the [original profile](top10.md) switched to IR960 on both timed replays. Together, the three routines executed **9.35% fewer instructions** than optimized GCC on the long replay and **9.80% fewer** on a new route. They account for a smaller part of the full engine, so swapping just these three saved **0.53% and 0.60%** of total instructions.

## Which functions improved

All counts exclude eight warm-up frames. Both columns for each route use the same definitions, key sequence, WAD and emulator settings. The 640-frame [route](../experiments/three/route.txt) was set aside before tuning and includes two automap visits.

| Function | 2,000 GCC | 2,000 IR960 | Change | 640 GCC | 640 IR960 | Change |
|---|---:|---:|---:|---:|---:|---:|
| `AM_clipMline` | 14,874,184 | 13,608,296 | −8.51% | 2,577,780 | 2,358,106 | −8.52% |
| `R_DrawSpanLow` | 10,491,000 | 8,655,075 | −17.50% | 6,948,720 | 5,732,694 | −17.50% |
| `R_MapPlane` | 15,132,826 | 14,447,467 | −4.53% | 9,966,788 | 9,491,672 | −4.77% |
| **Three combined** | **40,498,010** | **36,710,838** | **−9.35%** | **19,493,288** | **17,582,472** | **−9.80%** |

The [lowering driver](../experiments/ten/lower.py) enables these changes only for the three reviewed IR bodies in `--three`. The seven earlier winners use the same code as the [previous study](tune.md). All ten executed fewer instructions than GCC on each timed replay. The [receipt](three.json) lists their individual counts.

- **Span drawing** accounted for 1,835,925 of the 3,787,172 instructions saved on the long replay. The [backend](../ir960.py) combines complementary masked fields with i960 `modify`. The [module pass](../modules.py) keeps three checked coordinates in registers, reloading them only if the diagnostic returns. It requires explicitly identified, separate ordinary words. Unknown stores and calls invalidate reuse. The hot path takes 33 instructions per call, down from 41 in prior IR960 and 40 in GCC. It now matches GCC at 11 loads per call.
- **Automap clipping** saves both pointers with `movl`. It places common paths together, preloads default flags before comparisons when safe and skips unused OR operations. On the long replay, it executed one fewer load and one fewer branch per call than GCC.
- **Plane mapping** saves the three arguments with `movt`. Cache hits and ordinary lighting can continue directly into their shared code. Compared with GCC, the function executed 282,056 fewer branches on the long replay with identical load and store counts.

## Whole engine and measured FPS

The 20 substitutions cover 18 Doom functions and two newlib routines. All other code comes from the same GCC v20 build. The middle row uses GCC only for the three functions above within that set. It isolates the effect of this round. The first and last rows measure the cumulative difference.

| Compiler selection | 2,000 instructions/frame | 640 instructions/frame | 2,000 emulator FPS | 640 emulator FPS |
|---|---:|---:|---:|---:|
| GCC for all 20 | 390,181.94 | 541,436.66 | 101.97 (101.64–102.61) | 69.02 (68.68–69.19) |
| IR960 for 17, GCC for these three | 356,598.84 | 506,470.67 | 109.57 (107.63–110.51) | 73.18 (73.03–73.25) |
| IR960 for all 20 | 354,697.65 | 503,447.23 | 108.92 (108.15–110.04) | 72.82 (72.70–74.28) |

Against the 20-function GCC rebuild, median emulator throughput rose by **6.82% and 5.52%** on the long and new routes respectively. Total instructions per frame fell by 9.09% and 7.02%.

Switching only the last three functions to IR960 changed median FPS by -0.59% and -0.49%. The ranges overlap on both routes. Three trials show a repeatable reduction in instructions but no clear throughput improvement from this change alone.

An untimed comparison against the previous 20-function IR960 build found 0.79% fewer instructions per frame on the long replay and 0.75% fewer on the new route. This compares the same substitution set before and after the compiler changes.

The final image has 381,104 executable bytes, 32 fewer than the 17-function mix and 1,440 fewer than the 20-function GCC rebuild. The totals include displaced weak bodies. Compared with GCC across all 20 substitutions on the long replay, IR960 issued 614,060 fewer loads. Modeled instruction misses fell from 3,111,455 to 2,850,562, while modeled read misses rose from 54,739,641 to 55,177,808. These counters do not capture real PCI or board timing.

## Verification and reproduction

Run `./run.sh --three` with the [local toolchain and inputs](top10.md#verification-and-reproduction). The script rebuilds the images in a temporary directory, using Docker with networking and pulling disabled. It uses patched GCC 3.3.6 at `-O2 -funroll-loops`, FTLC at `-O2` and the same v20 inputs as before. The earlier `--top10` and `--tune` experiments remain available.

- The [study](../experiments/three/study.sh) runs each timed image in a fresh PyPy process for three serial trials in rotating order. Median and range use 1,992 and 632 measured frames. The timer includes host callbacks and hashing, excludes startup and linking, and runs from the end of frame eight to the last frame. This measures Mac emulator throughput. VM integration, physical 80960RS speed and display delivery remain separate questions.
- The [replay checks](../experiments/tune/verify.py) include warm-up frames. They compare the first 64 bits of SHA-256 over each visible 64,000-byte frame against the original GCC control. The 168- and 2,000-frame scripts use recorded sequences. The 512- and 640-frame scripts use fresh controls. The 168- and 512-frame runs are validation only.
- The [recorder](../experiments/three/record.py) checks entry counts, symbol addresses, deterministic counters and hashes. For the matched 17-function mix and the previous IR960 build, every other profiled symbol must have the same instruction count as in the final build. It also checks that the three coordinate words occupy distinct aligned addresses.
- [Direct tests](../experiments/three/direct.py) exercise each of four linked builds. They check 6,561 clipping cases with guarded output, 517 span cases including five simulated returning errors, and 512 plane cases divided equally between cache hits and misses. Span tests inspect pixels from the actual span routine. Plane tests check the cache and drawing globals and count dispatches using a callback. Replays use the real engine callbacks. Unvisited paths and hidden state remain outside the frame comparison.

All 3,320 frame hashes matched across four routes. The two shorter verification scripts used 703,614.62 and 452,913.16 instructions per frame with IR960. The short 168-frame script did not enter the automap after warm-up. All 34 compiler tests and 7,590 direct cases per build passed.
