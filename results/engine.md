# Eight Doom functions on the i960 emulator

[All studies](../docs/improvements.md#all-studies-in-order) · [Previous · study](README.md) · [Next · top10](top10.md) · [Raw data](engine.json)

On 2026-12-27 the mixed IR960 engine used **4.61% fewer instructions per frame on the short replay and 1.71% fewer on the long replay** than GCC 3.3.6 patched3 rebuilding the same eight functions with loop unrolling. Relative to the original GCC v20 image, the reductions were 10.02% and 6.55%. GCC still supplies the rest of the engine.

Every build matched the original visible frame hashes on both scripted Freedoom 0.13.0 replays. All ten symbol entry counts also matched in each measured window. The [machine-readable results](engine.json) include hashes, link addresses, cache counters and unrounded measurements.

## Executed i960 instructions per frame

The short replay measures frames 9–168 and the long one measures frames 9–2,000. The eight warm-up frames count toward correctness only. The last column includes the original code retained by the linker in each image.

| Build | Short | Long | Executable bytes |
|---|---:|---:|---:|
| Original v20 GCC | 852,088.54 | 546,418.73 | 373,104 |
| IR960 column only, previous policy | 834,100.74 | 535,670.13 | 373,920 |
| IR960 engine, previous column policy | 782,634.31 | 521,190.50 | 374,896 |
| IR960 engine, factor 4 column | 770,384.31 | 513,713.07 | 375,216 |
| IR960 engine, adaptive column | 766,713.57 | 510,604.82 | 375,856 |
| GCC engine, unrolled | 803,758.54 | 519,492.10 | 376,096 |
| IR960 engine and memory routines | 719,641.97 | 368,239.32 | 376,096 |
| GCC engine and memory routines, unrolled | 760,838.52 | 391,108.81 | 376,416 |

The previous column policy reproduced the [earlier one-function benchmark](README.md) exactly for instructions, loads and stores. With seven more engine functions it still used 0.33% more instructions than tuned GCC on the long walk. The adaptive column unroll saved another 10,586 instructions per frame there and added 960 bytes. All three eight-function IR960 builds differ only in the column policy. The same replays guided tuning and evaluation.

### Separating the memory routines

Rebuilding the two byte loops from newlib 1.11.0 alongside the eight engine functions reduced instructions by 5.41% and 5.85% relative to GCC rebuilding all ten. Against the original v20 GCC image the reductions were 15.54% and 32.61%. The memory routines account for 79.9% of that long-replay reduction. IR960's main fill loop issues eight byte stores per iteration and tuned GCC issues four. The original size-optimized loop makes the original-image comparison particularly sensitive to time spent filling memory.

These are functional emulator instruction counts. They omit the physical costs of memory, PCI and register-window spills. Code placement changes modeled cache misses. The results establish no hardware speedup or FPS change and apply only to this v20 workload.

## Coverage and independent checks

The first two columns count visits to function entry addresses after warm-up. The last two sum instructions across the direct tests, including return. Each compiler passed 13,468 direct cases. `M_ClearBox` and `P_AproxDistance` had no measured replay entries. GCC used fewer instructions in the direct column and screen-copy tests.

| Function | Short entries | Long entries | Cases per compiler | GCC direct | IR960 direct |
|---|---:|---:|---:|---:|---:|
| `FixedMul` | 607,155 | 2,636,155 | 4,196 | 71,332 | 46,156 |
| `R_PointOnSide` | 16,053 | 76,725 | 1,536 | 38,895 | 32,768 |
| `P_AproxDistance` | 0 | 0 | 1,536 | 26,174 | 18,413 |
| `M_ClearBox` | 0 | 0 | 1 | 11 | 7 |
| `M_AddToBox` | 10,268 | 154,412 | 256 | 3,406 | 2,696 |
| `doom_span` | 90,630 | 262,275 | 5,136 | 9,213,360 | 8,819,320 |
| `doom_column_c` | 89,825 | 314,094 | 135 | 65,467 | 66,005 |
| `doom_screen_copy` | 160 | 1,992 | 64 | 11,667,268 | 11,688,697 |
| `doom_nl_memset` | 4,953 | 21,727 | 304 | 972,952 | 765,768 |
| `doom_nl_memcpy` | 20,611 | 214,104 | 304 | 1,664,344 | 1,663,256 |

The [direct tests](../experiments/engine/check.py) use independent Python references, seeded inputs, memory guards and preserved-register checks. They include signed extrema for fixed multiplication, axial and oblique partition lines, span lengths 0–320 at eight offsets in both detail modes, clamped and wrapping columns and all 64 pairs of screen alignment offsets.

## Reproduce offline

Run `./run.sh --engine` from the IR960 repository with the [local toolchains](../docs/benchmarks.md#reproduce-on-the-apple-silicon-development-mac) already present. The benchmark uses local Docker images with pulling and networking disabled. The printed build directory contains `engine.json`, individual frame logs, IR, assembly, images and link maps.

- `I960_ROOT` defaults to the sibling `../i960` at revision `86bc7e6f`. It supplies the column kernel and offline profiler including `keys.txt` and `keys3.txt`.
- `I960_WORK` defaults to `$HOME/Documents/i960-doom-repro-20261129`. It supplies `var/v20-patched3-mac/eng/doomgeneric-e257a09527062bfb986b6e5e0780839b6cbd5b71/doomgeneric`, the matching `plat/doom-platform.o`, `src/newlib-1.11.0`, `wad-pinned/freedoom1.wad`, FTLC and the cross-toolchain.
- [Extraction](../experiments/engine/units.py) isolates existing bodies, supplies declarations, exposes static helpers and selects the size-optimized newlib source branches. Both compilers consume the same generated C files. FTLC uses `-O2` and the patched adaptive unroll policy by default. Matched GCC uses `-mrp -mold-align -O2 -funroll-loops -fno-strict-aliasing -ffreestanding -fno-builtin`.
- [Relocation handling](../experiments/engine/redirect.py) checks the original object hash and two exact span tail calls before replacing section-relative targets with equivalent named relocations in a copy. [Linking](../experiments/engine/link.sh) weakens only the selected functions. [Verification](../experiments/engine/report.py) checks the final symbol addresses, key and WAD hashes, baseline counters and all 2,168 visible frame hashes per image. The profiler retains the first 64 bits of SHA-256 over 64,000 pixels per frame. Equal frames cannot establish equality of hidden game state.
