# JT cost model, decoder stores and Doom placement

[All studies](../docs/improvements.md#all-studies-in-order) · [Previous JT](jt-replay.md) · [Doom data](jt-cost.json) · [Gzip data](../ports/rtems/gzip/cache.json) · [FTLC on Apple Silicon](../docs/apple-silicon.md)

## Compiler decisions

The [JT policy](../jt.py) prices candidate instructions using [Intel's Jx guidance](../docs/i960/optimization.md). It compares advancing pointers with scaled accesses, scalar moves with register groups, masks with modify, and conditional selection with branch sequences. The weights estimate execution and instruction-fetch work. They exclude memory contention, stalls and physical cache latency.

Two new decisions affect these workloads. The backend reuses a zero scratch register across consecutive stores, saving 2,048 compression instructions in the general codec. In an eight-store fill with an unsigned count, it checks that two spare locals are available and all bytes have the same source. Starting at 32 bytes it peels unaligned bytes and broadcasts the low byte into a word. The bulk loop writes eight aligned words, leaving short groups and tails to the original code. The policy stays behind `--jt`. The ordinary IR960 default is unchanged.

## Gzip

The [fixed-block codec](../ports/rtems/gzip/codec.c) runs under RTEMS on the AcceleRAID board emulator. Each column sums four 4 KiB cases. Misses come from individual cold functional replays with identical addresses. Each replay must match the corresponding board count and bytes. The two tuned builds include packed Huffman tables and the specialized paths described in the [previous study](jt-replay.md). The new path requires `--jt-packed` in the gzip runner.

| Build | Bytes | Encode instructions | Decode instructions | Encode I / read / write misses | Decode I / read / write misses |
|---|---:|---:|---:|---:|---:|
| GCC -O2 | 2,656 | 2,082,080 | 1,512,006 | 374 / 16,384 / 5,189 | 343 / 9,785 / 2,082 |
| GCC -O2 unrolled | 3,472 | 2,031,408 | 1,463,920 | 470 / 16,384 / 5,189 | 465 / 9,785 / 2,082 |
| GCC -O3 unrolled | 7,328 | 1,148,005 | 940,226 | 580 / 16,373 / 5,193 | 467 / 9,785 / 2,090 |
| Previous --jt | 8,144 | 798,759 | 936,011 | 509 / 16,384 / 5,189 | 397 / 9,785 / 2,082 |
| [Current --jt](../ports/rtems/gzip/cost.json) | 8,144 | 796,711 | 936,011 | 495 / 16,384 / 5,189 | 397 / 9,785 / 2,082 |
| Previous JT tuned | 5,712 | 525,197 | 337,415 | 373 / 19,509 / 5,229 | 302 / 10,229 / 17,290 |
| [JT packed](../ports/rtems/gzip/packed.json) | 6,128 | 525,197 | 324,150 | 373 / 19,493 / 5,189 | 380 / 10,349 / 6,833 |

The [literal path](../ports/rtems/gzip/jt_tuned.py) accumulates up to four bytes in a register and flushes before a match, end marker or error. The [match loop](../jt_patterns.py) peels to word alignment. At distances of at least four it copies aligned words or joins two aligned source words. Short distances retain ordered byte operations because earlier stores can supply later loads within one group.

The packed decoder saves 3.93% of instructions and 60.48% of write misses over the previous tuned build. It adds 416 code bytes, 78 instruction misses and 120 read misses. Compression instructions remain identical. Small changes to encode cache counts can result from relocating embedded tables. These measurements cover the four training inputs and one fixed block per member.

## Doom

Each replay uses the same v20 base and 30 substitutions as the [previous study](jt-replay.md). GCC 3.3.6 patched3 uses `-funroll-loops` in both unrolled builds. The [audit](../experiments/jt/cost/record.py) checks historical binary and counter identity for the five controls, frame hashes, view indices and every placement pair's instruction count on every frame. The functional model uses 16 KiB two-way I-cache and 4 KiB direct-mapped D-cache with 16-byte lines, word validity and no write allocation.

The general JT build first runs in ordinary link order. Its [layout variant](../experiments/jt/cost/layout.sh) moves two bounding-box helpers to the end and adds two 16-byte gaps to keep renderer addresses stable. The [optimized variant](../experiments/jt/cost/link.sh) retains the previous specialized Swift + JT code and adds 32 bytes after the box helpers. Both are benchmark-specific linker choices. The two routes informed the layout.

Each row reports executable text including padding, linked span through BSS excluding dynamic heap, median and mean instructions per complete 3D frame, mean misses per such frame and host emulator FPS. FPS uses total selected views divided by their summed elapsed time in each process, then the median of two runs. The seven primary images ran in reverse order on the second pass. The general layout variant ran separately. Small timing differences are inconclusive. The JSON includes full-window throughput and renderer-only counts.

### 640 frames, 413 complete views

| Build | Text bytes | Linked bytes | Median instructions | Mean instructions | I misses | D read misses | D write misses | FPS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| GCC -O2 | 386,064 | 832,720 | 788,214 | 781,513 | 2,706 | 39,483 | 76,065 | 48.62 |
| GCC -O2 unrolled | 389,632 | 836,288 | 701,602 | 697,544 | 3,035 | 40,056 | 76,094 | 50.42 |
| GCC -O3 unrolled | 389,664 | 836,320 | 691,459 | 685,735 | 3,114 | 39,725 | 76,082 | 51.51 |
| Previous --jt | 387,120 | 833,776 | 653,478 | 647,915 | 2,915 | 40,104 | 76,316 | 51.56 |
| Current --jt | 387,200 | 833,856 | 650,107 | 642,712 | 3,248 | 40,288 | 72,444 | 52.62 |
| Current --jt with layout | 387,232 | 833,888 | 650,107 | 642,712 | 2,891 | 40,541 | 72,832 | 53.52 |
| Previous Swift + JT | 514,912 | 2,617,652 | 316,014 | 319,403 | 2,643 | 35,670 | 40,893 | 82.23 |
| Swift + JT with layout | 514,944 | 2,617,684 | 316,014 | 319,403 | 2,430 | 35,557 | 40,851 | 83.11 |

### 2000 frames, 750 complete views

| Build | Text bytes | Linked bytes | Median instructions | Mean instructions | I misses | D read misses | D write misses | FPS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| GCC -O2 | 386,064 | 832,720 | 765,281.5 | 737,746 | 2,769 | 36,230 | 77,032 | 52.51 |
| GCC -O2 unrolled | 389,632 | 836,288 | 692,174.5 | 646,208 | 2,992 | 36,304 | 77,032 | 57.50 |
| GCC -O3 unrolled | 389,664 | 836,320 | 678,211 | 635,587 | 3,069 | 36,116 | 76,982 | 56.95 |
| Previous --jt | 387,120 | 833,776 | 638,251.5 | 601,562 | 2,906 | 36,881 | 77,407 | 57.15 |
| Current --jt | 387,200 | 833,856 | 632,452.5 | 595,198 | 3,274 | 36,989 | 72,537 | 58.94 |
| Current --jt with layout | 387,232 | 833,888 | 632,452.5 | 595,198 | 2,878 | 37,135 | 72,604 | 58.88 |
| Previous Swift + JT | 514,912 | 2,617,652 | 324,573 | 296,811 | 2,512 | 32,188 | 38,638 | 95.23 |
| Swift + JT with layout | 514,944 | 2,617,684 | 324,573 | 296,811 | 2,275 | 32,114 | 38,591 | 97.25 |

The general compiler saves 3,371 median instructions on the short route and 5,799 on the long one. Without placement work, growing the fill moves other functions and increases instruction misses. The adjusted layout lowers them below the old JT levels on both routes. The two Swift + JT images execute the same number of instructions frame by frame. Restoring the renderer addresses removes most of the instruction-cache regression seen in the last study for 32 additional bytes. The adjusted specialized image still consumes much more memory than the general one.

## Verification and reproduction

The tests use the [same offline build trees](jt-replay.md#offline-reproduction) as commit `a2319b4`. Retain that revision's `jtbench/` directory, gzip controls, experimental object and tuned build. For a fresh run, use that commit to prepare them before switching to this revision. The comparison checks the old hashes and counts so updated images cannot silently replace the controls. Both routes omit eight warm-up frames. Verified all frame hashes in both repetitions, 13,468 direct Doom cases per candidate, 3,456 additional fill cases and 640 externally generated fixed blocks. Each new codec also passed 175 round trips, one external member and 176 corrupted CRCs.

```sh
python3 -m unittest discover -s tests
IR960_PYTHON=pypy3 bash experiments/jt/run.sh
bash ports/rtems/gzip/run.sh "$RTEMS_BUILD" --jt
bash ports/rtems/gzip/run.sh "$RTEMS_BUILD" --jt-packed
bash ports/rtems/gzip/cache.sh "$RTEMS_BUILD"
bash experiments/jt/cost/run.sh "$DOOM_BUILD"
PYTHONPATH=. pypy3 experiments/jt/cost/check.py "$DOOM_BUILD/jtcost" "$RTEMS_BUILD/gzip-packed"
```

The [runner](../experiments/jt/cost/run.sh) writes raw traces and the audited report in `jtcost/`. The cache comparison checks each of 88 calls across 11 variants. These results establish functional correctness on the tested inputs and emulator workload. Physical card throughput remains unmeasured.
