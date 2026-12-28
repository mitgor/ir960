# The next ten Doom functions and emulator FPS

[All studies](../docs/improvements.md#all-studies-in-order) · [Previous · engine](engine.md) · [Next · tune](tune.md) · [Raw data](top10.json)

On 2026-12-27 the ten new IR960 functions executed **3.18% fewer instructions on the 168-frame replay and 6.12% fewer on the 2,000-frame replay** than the same ten compiled by optimized GCC. Holding every other function fixed, that reduced total instructions per frame by **0.80% and 1.68%**. The emulator counted exactly the same number of instructions outside the ten on each matched pair.

The cumulative comparison includes eight earlier Doom functions and the two newlib routines from the [previous study](engine.md). Compiling all twenty with IR960 reduced whole-replay instruction counts by 6.16% and 7.44% against rebuilding all twenty with optimized GCC. The remaining code in every image comes from the same GCC v20 build.

All five images matched all **2,168 visible frame hashes** against the original GCC control. Every new target was entered on the long replay. The short replay reached seven. All 18 compiler tests passed.

## Timing

FPS is the number of emulated frames produced per second of Mac wall time, including frame hashing and host callbacks. The table shows medians and ranges across three serial trials per configuration. Each trial starts a fresh PyPy process. A monotonic timer runs from the end of frame 8 to the last frame, covering 160 or 1,992 frames. Process startup, linking, initialization and the first eight frames are excluded. The short and long scripts exercise different scenes.

| Build | Short instructions/frame | Long instructions/frame | Short emulator FPS | Long emulator FPS | Executable bytes |
|---|---:|---:|---:|---:|---:|
| GCC for all 20 | 762,023.21 | 390,181.94 | 42.26 (42.22–42.37) | 101.24 (100.96–101.42) | 382,544 |
| GCC for the new ten, IR960 for the previous ten | 720,826.66 | 367,312.44 | 43.80 (43.74–43.85) | 104.94 (104.58–105.60) | 382,224 |
| IR960 for all 20 | 715,058.88 | 361,141.81 | 44.93 (44.39–45.37) | 107.80 (107.50–108.99) | 381,296 |

The median FPS changes for the new ten were +2.57% and +2.72%. Against the all-twenty GCC rebuild they were +6.31% and +6.47%. These timings describe this host and workload. PyPy compilation, scheduler activity and instruction mix can move elapsed time independently of instruction counts. The old bodies remain in the executables, so byte totals include code that is never entered.

Use this functional interpreter to compare compiler output. A QEMU guest can exercise host driver and device integration, adding guest and bridge overhead to timing. Neither setup measures 80960RS card FPS, real PCI transfers or browser delivery. Card timing requires a separate matched hardware run.

## Which functions changed

[The full ranking and timing samples](top10.json) cover 266 remaining symbols observed after warm-up in the prior mixed image. The ranking sums executed instructions across both replays without weighting each script equally. The top ten account for 231,502,534 of 370,571,182 remaining instructions (62.5%). Each percentage below compares IR960 with optimized GCC for that function. Negative means fewer instructions. The three automap functions ran only during the long measured window.

| Rank | Function | Original combined count | Long GCC/frame | Long IR960/frame | Short delta | Long delta |
|---:|---|---:|---:|---:|---:|---:|
| 1 | `R_RenderSegLoop` | 44,652,266 | 18,168.5 | 18,983.2 | +5.29% | +4.48% |
| 2 | `AM_drawWalls` | 38,621,722 | 19,602.2 | 17,102.7 | — | -12.75% |
| 3 | `V_DrawPatch` | 38,406,119 | 15,534.2 | 10,256.8 | -33.22% | -33.97% |
| 4 | `R_MapPlane` | 20,367,502 | 7,596.8 | 7,657.7 | +0.81% | +0.80% |
| 5 | `AM_drawFline` | 17,885,369 | 8,934.7 | 10,522.9 | — | +17.78% |
| 6 | `R_DrawColumnLow` | 16,967,550 | 6,623.1 | 6,307.7 | -4.76% | -4.76% |
| 7 | `AM_clipMline` | 14,715,948 | 7,467.0 | 8,181.9 | — | +9.57% |
| 8 | `R_DrawSpanLow` | 14,116,200 | 5,266.6 | 5,398.2 | +2.50% | +2.50% |
| 9 | `R_MakeSpans` | 12,891,572 | 5,624.2 | 4,824.8 | -14.62% | -14.21% |
| 10 | `R_DrawMaskedColumn` | 12,878,286 | 5,979.9 | 5,390.8 | -9.62% | -9.85% |

The largest saving came from `V_DrawPatch`. The two biggest long-run losses by instruction count came from `AM_drawFline` and `R_RenderSegLoop`. IR960 also issued more loads overall than the matched GCC build. Stores were identical. These differences matter on a memory-sensitive target.

## Exploratory mixed build

Selecting the compiler with fewer combined instructions for each new function kept IR960 for `AM_drawWalls`, `V_DrawPatch`, `R_DrawColumnLow`, `R_MakeSpans`, `R_DrawMaskedColumn` and GCC for the other five. With the previous ten IR960 substitutions unchanged, this build used 711,279.67 and 357,831.55 instructions per frame. That is 1.32% and 2.58% below the matched GCC control. One separate replay of each script verified the selection. The same workloads guided selection and evaluation, so a held-out script is the next check.

## Verification and reproduction

Run `./run.sh --top10` from the IR960 repository. Use the [previous offline inputs](engine.md#reproduce-offline) plus the reproduction workspace's `tree/game/doom` headers. The local Docker images run with pulling and networking disabled. The printed directory contains per-trial logs and ELF maps, assembly from both compilers, the full FTLC modules and `top10.json`.

1. Rebuild both previous images and require exact object hashes. [Profile](../experiments/ten/profile.py) the prior mixed image without truncating the rankings or splitting IR960 basic blocks into separate functions. Verify that every instruction is accounted for and the observed top ten match the compiled set.
2. Preprocess the six original translation units with the v20 definitions. Keep `doom_span` and `V_MarkRect` out of line in both builds. GCC 3.3.6 patched3 uses `-O2 -funroll-loops -mrp -mold-align -fno-strict-aliasing -ffreestanding -fno-builtin`. FTLC uses `-O2 -S --emit-ir`. The [module patch](../experiments/ten/module.patch) preserves external mutable globals and prints symbol bindings.
3. [Adapt](../experiments/ten/prepare.py) callback calls and known diagnostic argument lists for FTLC. [IR960](../modules.py) emits native indirect calls and links the original diagnostics. The word conversion is restricted to [reviewed bodies](../experiments/ten/reviewed.json). General wide arithmetic and arbitrary variadic calls remain unsupported. Any new source version needs fresh review of layout, widths and bindings. In particular, IR960 uses halfword and word loads for packed patch fields. Alignment behavior on the card remains unverified.
4. [Redirect](../experiments/ten/redirect.py) the two section-relative tail jumps in copies of the previous images and check the final symbol addresses. Preserve the automap's own file-local player pointer. Compare all 2,168 visible frame hashes per image against the historical GCC sequence, including warm-up. Check the ten entry counts and deterministic instruction counters on every timed trial. Each visible hash is the first 64 bits of SHA-256 over 64,000 bytes. These checks cover the exercised paths and visible pixels. They cannot establish equivalence of hidden state or unvisited error paths.
5. Rotate the timed order between IR960, the matched ten-function control and the twenty-function GCC rebuild. Record frame intervals in nanoseconds, input hashes, executable sizes, addresses, dynamic instructions and entry counts. Keep all source assets and game binaries local.
