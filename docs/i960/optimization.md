# Optimization priorities for the 80960JT core

[Architecture](architecture.md) · [Instruction index](instructions.md) · [Manual library](README.md) · [Gzip experiment](../../ports/rtems/gzip/study/README.md)

The AcceleRAID 160 uses an Intel 80960RS integrating a scalar 80960JT. The [RS data sheet, §2.2][rs] specifies 16 KiB of two-way instruction cache, 4 KiB of direct-mapped data cache, 1 KiB of on-chip data RAM and seven cached local register sets. Intel's [JT migration note, §4.1][jt] confirms Jx instruction compatibility. The execution costs below come from the Jx manual, Intel 272483-002. Treat them as code selection guidance. They exclude workload-dependent cache, bus, interrupt and register-window effects.

## Decisions for the backend

| Priority | Candidate | Evidence and adoption test |
|---|---|---|
| 1 | Prefer running pointers and small positive offsets for streaming loops | [Table B-10][address] lists one execution cycle for indirect or small-offset access, two for a displacement with scaled index, and six for register base plus scaled index. [IR960 address emission](../../ir960.py) currently folds indexed expressions. Keep the compact indexed form when computing a pointer would introduce extra spills or expensive setup. Profile early exits. The [gzip match experiment](../../ports/rtems/gzip/study/README.md) shows why. |
| 2 | Schedule independent work after a load or multiply | [Jx §§5.3.1.1–4][load] describe a one-cycle load-use stall even on a hit and a 2–4 cycle ordinal multiply. Try pointer advances or unrelated ALU work between producer and consumer. Respect condition-code dependencies, implicit register groups and memory order. Stores wait for pending loads. Never speculate volatile, device or possibly faulting accesses. |
| 3 | Emit `sel<cc> 0,1,dst` for a boolean that must become a word | [Jx §5.3.1.5][micro] explicitly recommends this. [Appendix B][reg] lists one cycle for select and [four for test][branch]. Keep compare-and-branch when the value only controls a branch. Check the [scalar emitter](../../ir960.py) and [native C emitter](../../ports/rtems/selfhost/compiler.c) separately. True selects the second source. |
| 4 | Make the likely path fall through and reduce repeated tests | [Jx §5.3.1.6][flow] gives one extra fetch cycle for a taken branch. The branch prediction hints in the [compiler manual, §12][compiler] concern Cx and Hx. The Jx has no such predictor. The fixed-tree probe uses a bit test, proven symbol bounds and a separate cold path. Check branch displacement after layout. |
| 5 | Price microcoded operations by goal | [Appendix B][reg] lists 6 cycles for `modify`, 7 for `extract` or `bswap`, 11 for `eshro`, and 4/5/6 for `movl/movt/movq`. [Module lowering](../../modules.py) combines masks and groups argument saves. Compare smaller code with simple ALU operations or independent scalar moves. Multiword memory operations have separate rules, especially for aligned bursts. |
| 6 | Account for the local register cache and multiplication destinations | [Jx §5.3.2][dest] warns about long operations targeting r3 near calls or interrupts. Try assigning long-lived multiply/divide results away from r3 when legal. Keep ABI preservation and register pressure in the cost. The [native allocator](../../ports/rtems/selfhost/registers/allocate.c) uses r3 as its tenth promoted slot. Profile deep calls and ISR latency on the card before changing policy. |

## Next Doom experiment

In [the shaded span generator](../../experiments/swift/planes.py), each repeated body computes a packed index with `modify`, then issues an indexed `ldos` immediately followed by a dependent `stos`. First move the independent texture-coordinate update between that load and store wherever the update already exists. This keeps the entry stride and final-pixel behavior. Test mask-and-OR expansion separately. If the stride changes, rebuild the width-dependent entry offsets in the same experiment. Longer code can raise instruction misses, as the [previous two-route study](../../results/swift.md#modeled-cache-misses-per-complete-3d-frame) found.

Use both replay routes, exact frame hashes, the same view selection, linked size, guest instructions, cache misses and matched card timings. Keep GCC 3.3.6 patched3 unrolled -O2 for continuity and add unrolled -O3 as a separate control. No Doom speedup has been measured in this study.

## Evidence boundaries

The [six gzip probes](../../ports/rtems/gzip/study/README.md) have emulator evidence. Their transformations are tied to the reviewed codec. The compiler-wide policies above are candidates for a JT speed mode. Evaluate them independently of a size mode and preserve the current reproducible instruction-count baseline. Do not equate manual execution costs with cycles measured on the board.

[rs]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/27332806-80960rs-datasheet.pdf#page=11
[address]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=514
[load]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=106
[micro]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=107
[flow]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=108
[dest]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=109
[reg]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=507
[branch]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=510
[compiler]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/65123004-compiler-users-manual.pdf#page=323
[jt]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/273176001-ja-jf-jd-to-jt.pdf#page=6
