# JT follow-up on copies, gzip and Doom

[All studies](../docs/improvements.md#all-studies-in-order) · [Roadmap](../ROADMAP.md#80960jt-speed-mode) · [Initial JT results](jt.md) · [Doom measurements](jt-doom.json) · [Gzip measurements](../ports/rtems/gzip/cache.json)

This report records commit `a2319b4`. For current commands and updated results see the [cost and cache study](jt-cost.md).

## Shared copy indices

The first JT strategy added two running pointers while retaining the original counter. With two streams sharing one index, [JT addressing](../jt.py) now keeps the scaled index for both. This removes two additions per unrolled iteration and preserves the termination test, scalar tail, memory widths and access order. Single streams remain eligible for pointer conversion.

| 16 pages | GCC -O2 unrolled | Default IR960 | First JT | Current JT |
|---|---:|---:|---:|---:|
| Copy | 50,224 | 41,056 | 49,264 | 41,040 |
| Copy with checksum | 282,768 | 270,480 | 278,688 | 270,464 |

The [seven-kernel span](jt-copy.json) grew from 1,280 to 1,296 bytes. The other five instruction counts stayed fixed. The kernel checks include 4,096 volatile accesses and 728 JT calls.

## Gzip

The **551,849** compression result came from [six experimental rewrites](../ports/rtems/gzip/study/README.md) applied after the [tuned build](../ports/rtems/gzip/tuned.md). The **798,759** run applied general JT policies to the original reviewed codec. The two measurements use the same four inputs and differ in code generation. The general mode still reproduces 798,759.

The new [reviewed build](../ports/rtems/gzip/jt_tuned.py) uses the JT backend with the earlier wrappers and fixed Huffman tables. It checks the input IR and generated assembly before binding [JT templates](../jt_patterns.py) to this register allocation. The templates construct a reflected CRC table from two nibble tables, stream whole words before a scalar tail, clear scratch eight words at a time and reject mismatches before the bounded byte loop. A bit test routes literals, and the encoder saves arguments only on its fallback. The decoder copies aligned runs four bytes at a time, keeping each store before the following load so short overlapping matches work. These bindings require explicit selection in the gzip runner. Other C programs receive only the general policies.

Each direction totals four 4,096-byte cases with repeated text, compiler source, binary and deterministic noise. This [fixed-block codec](../ports/rtems/gzip/codec.c) is a subset of gzip. The figures cover codec calls, excluding RTEMS startup and the harness. Code bytes include inline tables. GCC is patched3 3.3.6. Unrolled builds use `-funroll-loops`.

| Build | Bytes | Encode instructions | Decode instructions | Encode I / D read / D write misses | Decode I / D read / D write misses |
|---|---:|---:|---:|---:|---:|
| GCC -O2 | 2,656 | 2,082,080 | 1,512,006 | 374 / 16,384 / 5,189 | 343 / 9,785 / 2,082 |
| GCC -O2 unrolled | 3,472 | 2,031,408 | 1,463,920 | 470 / 16,384 / 5,189 | 465 / 9,785 / 2,082 |
| GCC -O3 | 6,496 | 1,185,668 | 981,745 | 465 / 16,391 / 5,193 | 351 / 9,785 / 2,082 |
| GCC -O3 unrolled | 7,328 | 1,148,005 | 940,226 | 580 / 16,373 / 5,193 | 467 / 9,785 / 2,090 |
| IR960 default | 8,832 | 1,220,861 | 1,053,726 | 572 / 16,384 / 5,189 | 426 / 9,785 / 2,082 |
| IR960 --jt | 8,144 | 798,759 | 936,011 | 509 / 16,384 / 5,189 | 397 / 9,785 / 2,082 |
| Prior tuned IR960 | 5,632 | 675,616 | 484,867 | 408 / 19,262 / 5,210 | 323 / 10,139 / 17,290 |
| Experimental IR960 | 5,648 | 551,849 | 372,434 | 383 / 19,522 / 5,243 | 286 / 10,185 / 17,290 |
| JT tuned | 5,712 | 525,197 | 337,415 | 373 / 19,509 / 5,229 | 302 / 10,229 / 17,290 |

JT tuned saves 4.83% on compression and 9.40% on decompression versus the experimental build, with 64 extra bytes. Against GCC -O3 unrolled it saves 54.25% of compression instructions, 64.11% of decompression instructions and 22.05% of code bytes. The tuned decoder's many byte stores cost substantially more modeled write misses. All four members match byte for byte. Additional tests cover 175 round trips, one external fixed block and 176 corrupt CRCs.

[RTEMS board emulator counts](../ports/rtems/gzip/jt-tuned.json) are checked against [functional replays](../ports/rtems/gzip/cache.py) for every variant, input and direction. The latter supply the cache counts. Each call starts cold at the same text address with the same buffer offsets, retaining the low address bits of the tuned board buffers. The functional model uses a 16 KiB two-way instruction cache and 4 KiB direct-mapped data cache, 16-byte lines, word validity and no write allocation. Layout affects misses. Neither the misses nor guest instruction counts establish physical throughput.

## Doom

Each build links the same v20 base with 28 game functions and two newlib functions replaced. The GCC flags apply to these substitutions. The -O2 unrolled image matches the historical GCC control byte for byte. For -O3, the linker binds renumbered automap statics to their original storage. The general pair uses the same reviewed FTLC bodies with JT disabled or enabled. The specialized pair starts from the [Swift study](swift.md). The hybrid uses JT for five remaining ordinary functions and moves 316 independent updates between dependent loads and stores in three specialized renderer functions. The prior lighting profile used both routes, so those results describe training workloads.

The [audit](../experiments/jt/doom/record.py) checks the WAD, keys, all frame hashes, view indices, timing bounds and repeatable guest counters. Each process skips eight warm-up frames. A complete 3D frame includes game logic, HUD, copy and presentation. The short route has 413 such frames out of 640 and the long route has 750 out of 2,000. The tables show instruction medians and means, mean cache misses per complete frame and median host emulator FPS from two runs. FPS uses total selected frames divided by their summed elapsed time per run. The two runs reverse the six primary builds. Plain -O2 ran separately. Treat small FPS differences as noise. The JSON also includes all post-warm-up frames and separate renderer counters.

### 640 frames

| Build | Text bytes | Linked bytes | Median instructions | Mean instructions | I misses | D read misses | D write misses | FPS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| GCC -O2 | 386,064 | 832,720 | 788,214 | 781,513 | 2,706 | 39,483 | 76,065 | 49.49 |
| GCC -O2 unrolled | 389,632 | 836,288 | 701,602 | 697,544 | 3,035 | 40,056 | 76,094 | 50.07 |
| GCC -O3 unrolled | 389,664 | 836,320 | 691,459 | 685,735 | 3,114 | 39,725 | 76,082 | 51.68 |
| IR960 default | 387,424 | 834,080 | 659,391 | 650,055 | 3,100 | 39,779 | 76,242 | 51.29 |
| IR960 --jt | 387,120 | 833,776 | 653,478 | 647,915 | 2,915 | 40,104 | 76,316 | 51.21 |
| IR960 Swift | 514,944 | 2,617,684 | 316,142 | 319,531 | 2,432 | 35,557 | 40,851 | 82.36 |
| Swift + JT | 514,912 | 2,617,652 | 316,014 | 319,403 | 2,643 | 35,670 | 40,893 | 82.54 |

### 2000 frames

| Build | Text bytes | Linked bytes | Median instructions | Mean instructions | I misses | D read misses | D write misses | FPS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| GCC -O2 | 386,064 | 832,720 | 765,281.5 | 737,746 | 2,769 | 36,230 | 77,032 | 53.13 |
| GCC -O2 unrolled | 389,632 | 836,288 | 692,174.5 | 646,208 | 2,992 | 36,304 | 77,032 | 56.30 |
| GCC -O3 unrolled | 389,664 | 836,320 | 678,211 | 635,587 | 3,069 | 36,116 | 76,982 | 57.88 |
| IR960 default | 387,424 | 834,080 | 631,716.5 | 599,947 | 3,064 | 36,406 | 77,274 | 59.12 |
| IR960 --jt | 387,120 | 833,776 | 638,251.5 | 601,562 | 2,906 | 36,881 | 77,407 | 57.77 |
| IR960 Swift | 514,944 | 2,617,684 | 324,697 | 296,936 | 2,279 | 32,114 | 38,591 | 97.63 |
| Swift + JT | 514,912 | 2,617,652 | 324,573 | 296,811 | 2,512 | 32,188 | 38,638 | 97.71 |

Text includes the unchanged engine and link padding. Linked bytes span text through BSS and exclude the dynamic heap. The specialized builds retain large lighting and rendering caches. The [JSON](jt-doom.json) also records guest heap usage and the maximum frame pointer.

General JT saves 304 text bytes and reduces instruction misses on both routes. It improves the short median by 5,913 instructions and worsens the long median by 6,535. Both routes use fewer instructions than unrolled GCC -O3, with similar measured emulator throughput. The specialized hybrid saves 128 and 124 median instructions respectively over Swift, while instruction misses rise by about 9% and 10%. The updates in the scheduler only reorder instructions. Other recompiled functions and link placement also change, so the hybrid measures their combined effect. Keep the existing defaults until a controlled placement study and physical measurements support a change.

## Offline reproduction

Use the [benchmark prerequisites](../docs/benchmarks.md) with the local toolchain and images. For Doom, set `I960_ROOT` and `I960_WORK` as in the [Swift study](swift.md). Set `DOOM_BUILD` to the build directory containing `swift/` from `./run.sh --swift`. The new runner writes raw traces and `results.json` into `jtbench/` there.

```sh
IR960_PYTHON=pypy3 bash experiments/jt/run.sh
bash experiments/jt/doom/run.sh "$DOOM_BUILD"
```

For gzip set `RTEMS_BUILD` to the [self-hosting build directory](../ports/rtems/selfhost/README.md#reproduce-offline) with the [register compiler](../ports/rtems/selfhost/README.md#register-allocation) already built. The first four commands prepare the controls and experimental object. The last two build and verify the new specialization and compare all nine cache replays.

```sh
bash ports/rtems/gzip/run.sh "$RTEMS_BUILD"
bash ports/rtems/gzip/run.sh "$RTEMS_BUILD" --jt
bash ports/rtems/gzip/run.sh "$RTEMS_BUILD" --tuned
bash ports/rtems/gzip/study/run.sh "$RTEMS_BUILD"
bash ports/rtems/gzip/run.sh "$RTEMS_BUILD" --jt-tuned
bash ports/rtems/gzip/cache.sh "$RTEMS_BUILD"
```
