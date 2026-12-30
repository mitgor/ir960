# IR960 roadmap

[Project home](README.md) · [Documentation](docs/README.md) · [All studies](docs/improvements.md)

## 80960JT speed mode

IR960 owns its frontend interface, validation, instruction selection, register allocation and ELF driver. The core must keep working in a fresh checkout with no external RTEMS tree. Platform startup, kernel archives, RTEMS tests and board-specific workloads belong under [ports/rtems](ports/rtems/README.md). This keeps the compiler usable for bare metal and other operating systems.

**Goal** — offer an explicit JT speed mode while retaining the default assembly and its recorded hashes. The target is the 80960JT core integrated in the 80960RS. [Intel manual findings](docs/i960/optimization.md) motivate the work. The [gzip probes](ports/rtems/gzip/study/README.md) saved 20.35% of guest instructions using codec-specific rewrites. Track those separately from compiler-wide results.

| Work item | First implementation | Evidence required before wider use |
|---|---|---|
| 1. Addressing | Recognize zero-based repeated streams and use advancing pointers with short displacements. | Compare addresses, access widths and order, short tails, spills and code size. |
| 2. Scheduling | Fill load and multiply dependency gaps with independent arithmetic inside a basic block. | Exercise aliasing, calls, labels, condition codes, volatile operations and multiply chains. |
| 3. Conditional selection | Use JT conditional select for word booleans and simple value choices. | Test signed and unsigned boundaries, both outcomes, identical inputs and spill fallback. |
| 4. Branch layout | Use edge counts to pick fall-through successors. | Verify true and false paths with phi copies, bit branches and loops. Profile a separate workload before tuning real code. |
| 5. Instruction costs | Avoid expensive microcoded register moves and mask merges where simple instructions fit. | Compare linked size, instruction cache pressure and real timing before adopting a default. |
| 6. Register allocation | Prefer safe globals for multiply results and avoid r3 for long operations. | Preserve ABI, test recursion, argument windows and pressure, measure deep calls and interrupt latency on hardware. |

### Evaluation and release

- [x] Publish the independent compiler and [object driver](tools/ir960-cc) with RTEMS as an optional consumer.
- [x] Make the six initial policies available through [`--jt`](docs/compiler.md#jt-speed-mode) in the IR, C and object drivers. Preserve old commands and default hashes.
- [x] Compare the [seven standalone kernels](results/jt.md) against the default and optimized GCC. Record instruction counts and linked spans. Keep executed work separate from physical timing.
- [x] [Remove extra page-copy updates](results/jt-replay.md) by sharing one scaled index across both streams. Preserve the existing trip count and volatile access sequence.
- [x] Rebuild the reviewed gzip module with [general policies](results/jt.md#gzip), verify every stream and measure it separately from the six hand-specialized probes.
- [x] Integrate the [reviewed JT gzip build](ports/rtems/gzip/jt_tuned.py) with reusable CRC, clear and match kernels. Check the original experimental baseline and count cache misses.
- [x] Try load scheduling in the [Doom shaded span](experiments/swift/planes.py). Check both routes with [plain and unrolled GCC controls](results/jt-replay.md), complete-frame medians, cache events, memory and FPS.
- [x] [Isolate Doom link placement](results/jt-cost.md) with identical instruction sequences and restored renderer addresses.
- [x] [Reduce JT data-cache misses](results/jt-data.md) using aligned block copies, adjacent duplicate byte stores and automatic placement of private rendering data. Replay both routes against the previous auto-placed builds and optimized GCC.
- [x] [Retain the previous Swift + JT layout](results/jt-data.md#preferred-layout-and-regression-check) and flag regressions separately on both Doom routes. Keep private data placement available for experiments.
- [x] [Choose JT link order automatically](results/jt-auto.md) from short instruction traces. Compare ordinary and hand-placed images on both routes without increasing text size.
- [x] [Pack gzip decoder stores](ports/rtems/gzip/jt_tuned.py) while preserving sequential overlap and partial-word padding.
- [x] Add [JT instruction weights](jt.py) and select wider fills with alignment guards. Compare both routes and all four gzip cases.
- [x] Add [six opt-in JT extensions](results/jt-next.md) and evaluate specialized builds against the previous IR960 and unrolled GCC -O3. Reach both complete 3D medians below 300,000 instructions with no route losing median FPS. Record the instruction-cache cost and rejected variants.
- [x] [Test compact wall, span and sprite paths](results/jt-icache.md) against the current renderer and unrolled GCC. Reject all three timed variants because both routes lost FPS.
- [x] [Reduce instruction misses with shared span dispatch](results/jt-wide.md) while keeping both complete-frame medians below 300,000 and preserving median emulator FPS against `dae49b0`.
- [x] [Test shorter loops and data placement](results/jt-balance.md) on both Doom routes and a separate script. Recover the cache losses in the experiment. Keep the shared-table build because median FPS fell.
- [x] [Isolate data placement on the shared-table renderer](results/jt-offset.md). Record process CPU and elapsed time. Reject the shift after a long-route median FPS loss despite fewer data misses.
- [ ] [Retest automatic Doom data placement on an idle host](results/jt-offset.md#idle-host-retest). Record host load and CPU share for all four pairs per route. Require unchanged instruction counts and instruction misses, fewer data misses, sub-300,000 medians and no FPS loss on either route.
- [ ] Measure the instruction footprint of the extra decoder paths on independent corpora. Check hardware timing before changing defaults.
- [ ] Compare RTEMS kernel and native compiler paths. Evaluate generated code on a physical 80960RS before enabling speed policies by default. Keep physical cycles, emulator FPS and guest instruction counts distinct.

## FTLC 0.5.5

- [x] [Six port steps](results/ftlc055.md) cover loop bounds, control flow, mandatory tail calls, C compatibility, external symbols and low-word arithmetic. Both Doom routes kept their previous guest images.

## Earlier milestones

**First release goal** — Link one IR960-compiled function into a GCC-built i960 application, reproduce its outputs exactly, and measure the effect on the whole application. Keep GCC as the default and make each substitution reversible at link time.

## 0. Baseline established on 2026-12-27

- [x] Import the FTLC 0.4.28 prototype from `i960-rtems` commit `86bc7e6f` and preserve [the original measurements](results.json).
- [x] Isolate the backend and functional interpreter. Check all seven exports with [Python alone](README.md#try-the-backend).
- [x] Pass 540 cases for each of IR960, patched GCC 3.3.6 `-O2` and GCC with loop unrolling. Sixteen cases per configuration enter through a GCC caller.

The [original table](results.json) counts executed instructions. IR960 spans 880 bytes against 1,344 for unrolled GCC. Ring space and ready-bit lookup save 55.56% and 20.43%, but both are synthetic. Page copies save only 1.94% without a checksum and 1.45% with one. The checksum alone costs two extra instructions per 64,768 bytes. These results leave hardware speed and FPS open.

## 1. Reject unsupported inputs

- [x] Compile [negative C cases](tests/reject.c) with the pinned frontend. The backend rejects an unsupported high-word product and an atomic read. Old volatile tags are also rejected.
- [x] Check signatures, operations, control flow, dominance, phi edges and the supported wide comparisons before printing the first instruction. [Regression tests](tests/test_rejection.py) exercise invalid batches and oversized spill frames.

The typed pointer contract still depends on the caller. A future frontend should carry C pointer and integer provenance explicitly.

## 2. Close the instruction gaps

- [x] Compare five policies, including an optional dependency-aware schedule. The selected adaptive policy reduces staging to **291,469** instructions against GCC’s 323,851 and the column loop to **1,285** against 1,362.
- [x] Exercise boundary lengths, alignments, wrapped texture coordinates and guards. Trace the width and order of all 4,096 page-test accesses per backend. [Measurements](results/README.md#unrolling) include the size tradeoff.

The scheduler stays opt-in until latency can be measured. Aliasing prevents reordering texture reads across destination stores in the general case.

## 3. Support calls and register spills

- [x] Verify nested direct calls in both directions for zero through eight arguments. Check stack alignment, saved registers, return values and guard bytes against GCC and independent references.
- [x] Exercise 24 live values, a cyclic phi exchange and a nested call on the spill path. Bound the frame and fail oversized functions.
- [x] Compile the actual `doom_column_c` definition. Support its signed extensions, pointer loads and conditional selects. Test 270 independent column cases.

The [interface limits](docs/compiler.md#signatures) still apply. Physical register-window spill behavior awaits card tests.

## 4. Test mixed builds offline

- [x] Link the original RAM1 staging loop, an extracted GCC helper and the same helper built by IR960. Verify every page, chained FNV, sequence, ACK, STOP and the host save regressions.
- [x] Replace one actual Doom renderer symbol. The mixed image matched 168/168 and 2,000/2,000 frame hashes with 2.11% and 1.97% fewer executed instructions per frame.
- [x] Expand to eight Doom functions and compare the same extracted C bodies against GCC with loop unrolling. Check the two newlib routines separately. The [engine study](results/engine.md) records direct tests, dynamic coverage and every replay configuration.
- [x] [Profile remaining GCC functions and compile the next ten](results/top10.md). Compare the new ten in isolation and all twenty substitutions together. Measure host replay FPS separately from target instructions.
- [x] [Tune `AM_drawFline` and `R_RenderSegLoop`](results/tune.md). Compare loads, branches and total instructions with both previous compilers. Check the mixed selection against an independent replay.
- [x] [Optimize `AM_clipMline`, `R_DrawSpanLow` and `R_MapPlane`](results/three.md). Check per-function instructions and memory traffic, compare the last three substitutions against GCC in isolation and time all twenty on a new route.
- [x] [Profile remaining GCC functions in the twenty-function image](results/next.md). Compile the next ten engine functions. Check each linked definition directly and compare emulator throughput against both GCC controls.
- [x] [Optimize the four remaining renderer functions](results/four.md). Reuse sprite bounds and wall setup values, unroll plane traversal and move the zero-vector check in `R_PointToAngle`. Compare matched builds with separate accounting for `abs`, modeled cache misses and emulator FPS.
- [x] [Optimize six hot functions in the 30-function engine](results/six.md). Specialize column addressing, span loops, wall state, fixed multiply, memory fills and screen copies. Validate exact accesses and compare both the previous IR960 build and optimized GCC controls.
- [x] [Optimize memory copies, columns, fixed multiplication, spans, automap walls and patch drawing](results/cross.md). Account for inlined work across callers and callees. Rebuild both controls and measure each order of the three emulator builds.
- [x] [Test paired pixels, texture reuse, post bounds, spans, short copies and cached automap walls](results/pairs.md). Beat 200,000 instructions per frame on the long replay. Separate the compiler-only profile and compare 3D views with automap frames.
- [x] [Optimize the 3D renderer](results/views.md). Measure renderer and complete-frame instructions and FPS separately. Both routes average below 400,000 instructions in the renderer.
- [x] [Bring the mean cost of complete 3D frames below 400,000 instructions on both routes](results/frames.md). Measure the five loop changes separately from stationary background reuse.
- [x] [Lower the median complete 3D frame below 400,000 instructions on both routes](results/median.md). Specialize the low-detail plane and wall paths and compare all three builds across six FPS rounds.
- [x] [Bring the median below 375,000 instructions on both routes](results/fast.md). Profile slow frames, specialize spans, solid walls and masked posts, index sprite visibility and compare FPS against previous IR960 and optimized GCC.
- [x] [Bring the median below 350,000 instructions on both routes](results/lean.md). Verify complete-frame FPS and separate instruction, data-read and data-write misses. Shift wall code to reduce conflicts and test lighting reuse under cache pressure.
- [x] [Reduce the wall-lighting cache and write misses](results/slim.md). The smaller banks and 16-bit counters saved 471.2 KiB of zero-initialized memory. The linked image saved 447.2 KiB including code and alignment.
- [x] [Bring the median complete 3D frame below 325,000 on both routes](results/swift.md). The medians reached 324,697 and 316,142. Total modeled misses and linked memory fell on both routes.
- [ ] Reduce the instruction misses from the longer span and column loops. Validate the lighting profile on an independent route and check that the long route keeps its 303-instruction margin.
- [ ] Reduce the lighting cache footprint and conflict misses. Check flat, lighting and opaque cache memory against the card layout. Measure the effect on the 90th percentile and emulator FPS.
- [ ] Reduce the instruction-cache cost of the new loops. Test the compiler-only path against the same 200,000 target, including a separate route dominated by 3D views.
- [ ] Generalize the reviewed passes for other compiler schedules. Prove alignment, aliasing and register liveness before applying them to new inputs. Check the effect of wide memory operations and extra branches on hardware.
- [ ] Review the remaining angle argument moves and the data read misses of the 30-function image before selecting functions for card tests.
- [ ] Add a replay that reaches `P_AproxDistance` and `M_ClearBox` after warm-up. Test the current SAV1 engine separately before drawing conclusions about its performance.
- [x] Compare the actual key FIFO slot calculation against GCC inlined and out of line, exercise the native FIFO test and run the host suite.

The [study](results/study.json) records hashes and counts. Keep the two experiments separate. The RAM1 images share the original SAV1 engine, while the renderer comparison uses the v20 offline engine.

## 5. Qualify on the AcceleRAID 160

- [x] Prepare the [RAM1 comparison](results/README.md#card-session) and reproduce the original padded SAV1 payload exactly.
- [ ] When the card is online, verify the live card, firmware and loader state. Alternate the original GCC and mixed RAM1 runners with matched settings. Record card timing, delivery timing, correctness, STOP and drain.
- [ ] Decide whether to retain the substitution from repeated measurements. The emulator supplies no physical timing evidence. Keep GCC as the production default until qualification.

No card access is required by the study. Firmware, flash and the production build remain unchanged.
