# FTLC 0.5.5 on i960

[All studies](../docs/improvements.md) · [Raw counters and trials](ftlc055.json) · [Offline runner](../experiments/ftlc055/run.sh) · [Previous renderer](jt-offset.md)

The port adds compiler coverage and correctness checks. It produced **the same timed code as previous IR960** on all three workloads. The baseline was `jt-icache` at `e745e4d` with FTLC 0.5.3, the shared span table, no extra data padding and the [latest kernel and codec passes](jt-next.md). The comparison uses patched i960 GCC 3.3.6 at `-O3 -funroll-loops`.

## Doom

| Route | Build | Complete 3D frames | Median instructions | Mean I misses | Mean D misses | Median host FPS |
|---|---|---:|---:|---:|---:|---:|
| 640 | Both IR960 builds | 413 | 290,081 | 2,417.9 | 74,812.1 | 90.55 |
| 640 | GCC | 413 | 691,459 | 3,113.6 | 115,807.3 | 53.15 |
| 2,000 | Both IR960 builds | 750 | 297,515 | 2,265.6 | 69,641.3 | 106.80 |
| 2,000 | GCC | 750 | 678,211 | 3,068.7 | 113,097.7 | 58.39 |

Each script excludes eight warm-up frames and selects every frame that rendered a view. Instructions and misses cover the complete selected frames, including work outside the renderer. FPS is the median of four ratios of selected frames to their combined elapsed wall time in the instrumented emulator. It depends on the host. The replay order was IR960 then GCC, reversed for the middle two rounds. Every frame hash matched the [reference](swift.json).

Both IR960 objects have SHA-256 `53373845903bfada447a9f0a8ff90ce528cc0f6804e3c5eac7868cf106d79aab`. The two versions share one set of samples. The [runner](../experiments/ftlc055/time.sh) times distinct images separately and [selection](../experiments/ftlc055/record.py) requires FPS at least equal to the prior build on **each** route and both medians below 300,000. The earlier data-placement trial stays disabled.

This is the mixed v20 engine benchmark. All 29 general JT objects were rebuilt and matched the previous compiler. The preferred image uses five of those directly, seven specialized objects generated from reviewed assembly and unchanged supporting objects. The seven source IR bodies matched before specialization. The final link includes the three [loop redirects](../experiments/jt/next/loops.py). GCC's 29 replacements were also rebuilt and matched its timed object. Both use the same remaining engine. IR960 text was 499,696 bytes against GCC's 389,664. The linked candidate passed 30,634 direct cases, 106 extra cases and 8,656 cache, renderer and boundary probes.

## gzip and RTEMS

| Workload | Build | Guest instructions | I misses | D read misses | D write misses | Total D misses |
|---|---|---:|---:|---:|---:|---:|
| gzip encode | Both IR960 builds | 456,959 | 424 | 19,605 | 1,044 | 20,649 |
| gzip encode | GCC | 1,148,005 | 580 | 16,373 | 5,193 | 21,566 |
| gzip decode | Both IR960 builds | 308,402 | 421 | 9,890 | 5,809 | 15,699 |
| gzip decode | GCC | 940,226 | 467 | 9,785 | 2,090 | 11,875 |
| RTEMS kernel | Both IR960 builds | 61,057 | 690 | 345 | 44,404 | 44,749 |
| RTEMS kernel | GCC | 79,535 | 693 | 346 | 44,405 | 44,751 |

gzip totals cover four pinned 4 KiB inputs. The board emulator counts were reproduced by cold functional cache replays using fixed buffer addresses. Each codec occupied 7,328 bytes. IR960 decode had **3,824 more data misses than GCC**, including 3,719 additional write misses. That gap already existed before the update. Four scratch alignments each passed 175 round trips, one external member and 176 bad-CRC tests.

RTEMS counts cover bounded Accele160 kernel startup. The ten substituted functions used 4,384 instructions against 22,862 for GCC and occupied 1,568 versus 1,440 bytes. Both IR960 payloads passed 941 direct checks apiece and had the same binary hash. The [kernel model](../experiments/ftlc053/rtems.py) replays instruction starts and explicit memory accesses. The cache studies use a 16 KiB two-way I-cache, a 4 KiB direct-mapped D-cache, 16-byte lines and no store allocation. D misses count read and write events. All measurements are emulated.

## Six port steps

1. **Loop bounds.** The pinned optimizer includes the 0.5.5 unrolling guards. Automatic, 4× and 8× policies passed zero-trip, unsigned wrap and bounded signed countdown checks.
2. **Control flow.** The upstream side-effect and phi fixes passed tests with a condition that changes memory, repeated values and loop-carried joins. The compiler retains its volatile access tags.
3. **Required tail calls.** The [export patch](../export.patch) preserves the marker. Direct register calls with an immediate matching return can emit `bx`. Local frames, spills, indirect helpers, known returns-twice calls and work after the call prevent this path. Each unroll policy ran 100,000 transfers through an external assembly object with zero additional call frames.
4. **C compatibility.** The compiler rejects a pointer switch and preprocessed nine original RTEMS units with their headers. The benchmark still uses its reviewed C extracts. Padding runs up to 64 bytes use byte stores. The [probe](../experiments/ftlc055/probe.py) checks GCC sizes, nested padding, bit-field masks and sentinels. This path is for ordinary RAM.
5. **Symbols.** Separate compilation preserves address-taken imports. Tests check callback retention in IR, resolve a data symbol and functions from another object, and reject duplicate or missing bindings. Unresolved weak references and arbitrary function-pointer dispatch remain unsupported.
6. **Low-word arithmetic.** The scalar `--jt` validator checks integer seeds, phi cycles and all consumers before accepting additional wide operations with only truncated results. The probe executes a multiply recurrence. Observable upper bits and address uses remain outside this transformation. No measured workload gained instructions or FPS from it.

## Reproduce offline

Use the local inputs from the [shared-table trial](jt-offset.md) and [kernel and codec study](jt-next.md). Set `I960_WORK` and `I960_ROOT` to absolute paths. Supply the verified local Linux bootstrap via `FTLC_BOOTSTRAP` if it is outside the submodule. The build needs cached Docker images, the toolchain, emulator sources, WAD and previous study directories. Run from the repository root.

```sh
export IR960_OFFLINE=1 PYTHONPATH=.
python3 -m unittest discover -s tests
bash experiments/ftlc055/run.sh "$DOOM_BUILD" "$RTEMS_BUILD" build/jt-next build/jt-offset/sparse.o
```

The runner writes to a new directory under `build/`. In the raw file `port` covers both Doom versions when `shared_image` is true. Kernel and gzip rows retain the earlier harness names `prior` and `next` for the previous and new IR960 builds.
