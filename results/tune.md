# Tuning the Doom automap and wall renderer

[All studies](../docs/improvements.md#all-studies-in-order) · [Previous · top10](top10.md) · [Next · three](three.md) · [Raw data](tune.json)

On 2026-12-27 the two largest instruction losses in the [previous study](top10.md) became wins on both routes that exercised them. The 2,000-frame replay saved **7,241,962 i960 instructions** over the previous IR960 build. The two functions account for the entire reduction. Emulator FPS did not show a clear improvement over that build.

## Inside the two functions

These are executed instructions after eight warm-up frames. GCC is patched 3.3.6 at `-O2 -funroll-loops`. The two IR960 builds use the same FTLC input and differ only in how these two functions are lowered.

| Replay and function | Calls | Optimized GCC | Prior IR960 | Tuned IR960 | vs GCC | vs prior IR960 |
|---|---:|---:|---:|---:|---:|---:|
| 168, `R_RenderSegLoop` | 10,334 | 8,914,852 | 9,386,313 | 8,557,628 | −4.01% | −8.83% |
| 2,000, `AM_drawFline` | 158,236 | 17,797,900 | 20,961,534 | 16,636,545 | −6.53% | −20.63% |
| 2,000, `R_RenderSegLoop` | 33,159 | 36,191,688 | 37,814,457 | 34,897,484 | −3.58% | −7.71% |
| 512, `AM_drawFline` | 17,316 | 2,035,819 | 2,408,452 | 1,902,548 | −6.55% | −21.01% |
| 512, `R_RenderSegLoop` | 13,143 | 14,502,465 | 15,019,254 | 13,838,485 | −4.58% | −7.86% |

The short replay never entered `AM_drawFline` in the measured window. The [module driver](../experiments/ten/lower.py) enables the following optimizations only for these two reviewed bodies with `--tune`.

- The [backend](../ir960.py) reuses the false operand register of a select when safe. It moves a single-use addition or subtraction into the conditional path and lets adjacent updates share a branch when the comparison is unchanged. An arithmetic sign shift and OR compute a signed unit step. Placing the pixel update before its loop test removes a backedge jump. The automap executed 2,197,878 fewer branches on the long replay.
- Indexed memory operations can absorb a constant added to the base before indexing. The [module pass](../modules.py) also reuses an ordinary load of the same type and address on a single-predecessor path. Stores, calls and joins interrupt reuse. This saves one load of `rw_x` per wall loop invocation. Wall loads still exceed GCC's by 1,255,843 on the long replay.

Executable sections shrank by 112 bytes to 381,184. The linked images retain the old weak functions. On the long replay, modeled instruction misses fell from 2,969,338 to 2,867,087 while modeled data read misses rose from 55,153,816 to 55,289,477. Instruction savings alone cannot predict board performance.

## Whole engine and host timing

The comparison holds the [earlier eight Doom functions and two newlib routines](engine.md) at IR960 and changes the next ten. The rest of the v20 engine stays at GCC. The table gives instructions per measured frame and median host FPS with the observed range from three serial trials in rotating order.

| Build | 168 instructions/frame | 2,000 instructions/frame | 168 FPS | 2,000 FPS |
|---|---:|---:|---:|---:|
| GCC for the next ten | 720,826.66 | 367,312.44 | 44.11 (44.04–44.30) | 105.74 (105.68–106.47) |
| Prior IR960 for all 20 | 715,058.88 | 361,141.81 | 45.22 (44.69–45.26) | 109.62 (108.24–109.73) |
| Tuned IR960 for all 20 | 709,879.59 | 357,506.29 | 45.16 (44.85–46.54) | 108.53 (107.32–110.24) |

Tuning saved 0.72% and 1.01% of all instructions over prior IR960. Its median FPS was 0.14% and 0.99% lower, with overlapping ranges. Against the matched GCC build, tuned IR960 used 1.52% and 2.67% fewer instructions and produced 2.38% and 2.64% higher median FPS.

## Independent route

The [512-frame input](../experiments/tune/route.txt) adds two Tab presses to the second movement script to open and close the automap. The route and the compiler selections were fixed before testing. The initial validation pass compared all seven images to the untouched GCC v20 control.

| Build | Instructions/frame |
|---|---:|
| Original v20 GCC | 614,762.82 |
| Optimized GCC for all 20 | 491,055.37 |
| GCC for the next ten | 465,222.06 |
| Prior IR960 for all 20 | 459,192.18 |
| Tuned IR960 for all 20 | 455,845.61 |
| Previous five IR960 choices among the next ten | 456,786.01 |
| Seven IR960 choices among the next ten | 455,204.16 |

The seven-function selection adds the two tuned functions to the previous five winners. It keeps `AM_clipMline`, `R_DrawSpanLow` and `R_MapPlane` at GCC. It also used the fewest instructions on the original scripts, at 709,047.02 and 356,598.84 per frame. Its advantage over tuned IR960 on the independent route was only 0.14%.

In four subsequent pairs with alternating order, tuned IR960 delivered **76.91 emulator FPS** (75.72–77.30) against **72.35** (71.65–72.81) for optimized GCC across all 20 substitutions. This is a 6.30% increase in median host throughput and a 7.17% reduction in instructions per frame. This comparison includes all earlier substitutions. The first validation pass was excluded from timing.

## Reproduce offline

Run `./run.sh --tune` with the [local inputs and toolchain](top10.md#verification-and-reproduction). The original `--top10` command still produces the earlier code. The new run reuses that ranking, verifies the baseline object hashes, and writes [the receipt](tune.json), assembly, maps, logs and trial profiles to the printed build directory. Docker runs without network access.

- The [verifier](../experiments/tune/verify.py) compares the first 64 bits of SHA-256 over each visible 64,000-byte frame, including warm-up. Tuned IR960 matched all 2,680 frames. The original scripts use the saved GCC sequences and the independent route uses a fresh control. Repeated counts must agree. For both the full and selective builds, the two function deltas must explain the whole change.
- [Direct tests](../experiments/tune/direct.py) call each linked version with 7,154 line cases and 512 wall cases. The line reference uses integer interpolation and checks guard bytes. Wall cases cover clipping, plane bounds, masked columns, light selection, empty and reversed spans, single columns and full width. They leave texture drawing callbacks to the engine replays. The checks cover exercised paths and visible outputs. Hidden state and unvisited error paths remain unverified.
- FPS measures Mac wall time from the end of frame eight through the final frame in a fresh PyPy process, including frame hashing and host callbacks. Use a VM for driver integration and a physical card for 80960RS timing. Neither was used here.
