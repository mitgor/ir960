# IR960 compiler roadmap

[Session handoff](docs/compiler-handoff.md) · [Compiler guide](docs/compiler.md) · [Test matrix](docs/benchmarks.md) · [Completed studies](docs/improvements.md)

IR960 is a freestanding i960 compiler. Its primary target is the 80960JT core in the 80960RS. Keep the standard compiler usable from a clean checkout. Use representative applications as fixed tests. Runtime, engine and board development have separate owners and workspaces.

## Current baseline

- [x] Establish the standalone Python backend, C exporter, ELF driver, optional RTEMS port and [architecture references](docs/i960/README.md).
- [x] Merge the [FTLC 0.5.5 baseline](results/ftlc055.md) in [PR #2](https://github.com/mitgor/ir960/pull/2). Capture [physical measurements](results/card055.md) separately from emulator results.
- [x] Port [FTLC 0.5.8](results/ftlc058.md) on `ftlc-0.5.8`. Preserve address typing, verify unsigned intervals and check code identity against the previous study. Both JT modes reproduce the [seven-kernel run](results/ftlc058/jt.json).
- [x] Verify the 0.5.8 exporter on [Linux x86-64 in CI](https://github.com/mitgor/ir960/actions/runs/52859179306) and [Linux arm64 locally](results/ftlc058.md). Both reproduced the seven-kernel assembly hash.

## Next compiler experiments

Work in this order. A successful experiment includes a small reproducer, a negative test that exercises the fallback, a comparison with previous IR960 and optimized GCC, and a written decision. Leave speculative passes opt-in.

1. **Unsigned intervals and selects.** Extend the [range probe](experiments/ftlc058/range.c) to nonconstant bounds, signed crossings and intervals touching zero or UINT32_MAX. Record the optimized SSA and first unsupported form. Try a general lowering only where operand evaluation, wraparound and condition-code use are proven equivalent. Check both branch outcomes and a forced spill.
2. **Pointer provenance.** Carry argument and result kinds from the exporter through validation. Cross-check them against explicit ABI signatures. Exercise pointer phis, integer truncation, casts and mixed calls. Keep the current i64 SSA distinction until an equally strict replacement passes.
3. **Loop setup and register pressure.** Inspect the one-instruction FNV gap between JT and unrolled GCC O2. Try reusable address or induction simplification. Check zero trips, short tails, 24 live values, nested calls and cyclic copies. Reject extra spills or larger hot loops that erase the saving.
4. **Memory traffic.** Profile stores and reloads in independent copy, fill and codec inputs. Evaluate alignment-aware loop versioning and spill placement. Require byte-for-byte output, unchanged volatile traces and fewer modeled misses without a throughput loss. Report the gzip decode write-miss gap separately.
5. **Scheduling and layout.** Compare load-use spacing, branch fall-through and code alignment with training and test profiles kept separate. Vary link addresses and report I misses, D misses, text span and peak memory. Recheck previously [rejected placements](results/jt-offset.md) before proposing a default.
6. **Cross-target qualification.** Run GCC callers and callees, recursion, register-window pressure and the optional RTEMS kernel tests. Track [subset self-hosting](ports/rtems/selfhost/README.md) independently from porting the full optimizer. Obtain separate hardware evidence before claiming cycle or board throughput improvements.

## 80960JT speed mode

Default output stays stable. [`--jt`](docs/compiler.md#jt-speed-mode) and [`--jt-next`](docs/compiler.md#experimental-jt-extensions) are explicit options. The [manual findings](docs/i960/optimization.md) guide these policies.

| Work item | First implementation | Evidence required before wider use |
|---|---|---|
| 1. Addressing | Recognize zero-based repeated streams and use advancing pointers with short displacements. | Compare addresses, access widths and order, short tails, spills and code size. |
| 2. Scheduling | Fill load and multiply dependency gaps with independent arithmetic inside a basic block. | Exercise aliasing, calls, labels, condition codes, volatile operations and multiply chains. |
| 3. Conditional selection | Use JT conditional select for word booleans and simple value choices. | Test signed and unsigned boundaries, both outcomes, identical inputs and spill fallback. |
| 4. Branch layout | Use edge counts to pick fall-through successors. | Verify true and false paths with phi copies, bit branches and loops. Profile a separate workload before tuning real code. |
| 5. Instruction costs | Avoid expensive microcoded register moves and mask merges where simple instructions fit. | Compare linked size, instruction cache pressure and real timing before adopting a default. |
| 6. Register allocation | Prefer safe globals for multiply results and avoid r3 for long operations. | Preserve ABI, test recursion, argument windows and pressure, measure deep calls and interrupt latency on hardware. |

See the [initial JT study](results/jt.md), [shared indexing](results/jt-replay.md), [instruction costs](results/jt-cost.md), [automatic placement](results/jt-auto.md) and [later passes](results/jt-next.md). Application-specific experiments remain historical evidence.

## Earlier milestones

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

Use the [benchmark protocol](docs/compiler-handoff.md#baselines-and-decisions-to-preserve). Begin with the seven independent kernels, then add gzip and RTEMS as applicable. Doom serves only as an optional fixed regression workload. Check ordinary generated objects separately from the mixed image. Require matching hashes, median complete 3D counts below 300,000 and no median FPS regression on either route. Record host load and repeat inconclusive timings. Keep the existing selection when a candidate fails.

The [chronological index](docs/improvements.md) preserves earlier application results, including the distinction between whole replays, renderer-only work and complete 3D frames.

## 5. Qualify on the AcceleRAID 160

The [0.5.5 board report](results/card055.md) is a reference for two workloads. Full ABI, deep register-window spills and interrupt behavior still need qualification. Keep board operations in the separate platform project. Record the compiler revision, flags, binary hashes and timing boundaries here when independently measured.
