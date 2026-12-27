# IR960 roadmap

**First release goal** — Link one IR960-compiled function into a GCC-built i960 application, reproduce its outputs exactly, and measure the effect on the whole application. Keep GCC as the default and make each substitution reversible at link time.

## 0. Baseline established on 2026-12-27

- [x] Import the FTLC 0.4.28 prototype from `i960-rtems` commit `86bc7e6f` and preserve [the original measurements](results.json).
- [x] Isolate the backend and functional interpreter. Check all seven exports with [Python alone](README.md#try-the-backend).
- [x] Pass 540 cases for each of IR960, patched GCC 3.3.6 `-O2` and GCC with loop unrolling. Sixteen cases per configuration enter through a GCC caller.

The [full table](README.md#measured-results) counts executed instructions. IR960 spans 880 bytes against 1,344 for unrolled GCC. Ring space and ready-bit lookup save 55.56% and 20.43%, but both are synthetic. Page copies save only 1.94% without a checksum and 1.45% with one. The checksum alone costs two extra instructions per 64,768 bytes. These results leave hardware speed and FPS open.

## 1. Make unsupported inputs fail reliably

- [ ] Start with two negative tests for the riskiest cases. Use a true 64-bit calculation whose upper half affects a returned word, and an atomic access that currently looks like a volatile word operation.
- [ ] Trace both through FTLC. Extend [the printer patch](volatile.patch) or reject the operation earlier when the text loses essential type or ordering information. Permit narrowing only for proven low-word uses. Keep synchronization in GCC.
- [ ] Validate every export and its ABI before emitting assembly. Diagnose the function, block and offending operation. Add cases for malformed phi edges, unsupported calls, excess arguments and register exhaustion.

**Exit when** every unsupported fixture fails with a useful diagnostic and no usable partial output, and all baseline cases still pass. Preserve a minimal reproducer for every miscompile.

## 2. Close the two largest instruction gaps

| Kernel | Current IR960 | Unrolled GCC target | First experiment |
|---|---:|---:|---|
| `stage_frame`, 64,768 bytes | 388,621 | 323,851 | Compare the existing two-byte loop with four- and eight-byte bodies. Preserve byte order and the FNV dependency chain. |
| `column`, 200 pixels | 1,510 | 1,362 | Interleave independent texture lookups and compare pointer updates with displacement stores. |

- [ ] Inspect emitted assembly and measure the loop body, entry and remainder separately. Sweep lengths around each unroll boundary, alignment offsets, wrapping fractions and destination guards.
- [ ] Report all seven counts and linked sizes for every candidate. Check volatile access order and width with a trace. A matching final buffer alone cannot detect reordered accesses.

**Exit when** each candidate has a reproducible comparison with both GCC builds. Aim for the targets above while retaining the size advantage over unrolled GCC. Keep the existing lowering if a change loses on the intended workload. Evaluate scheduling latency on hardware separately.

## 3. Support calls and register spills

- [ ] Derive the supported calling convention from small patched-GCC probes. Cover zero to eight scalar arguments, return values, stack alignment, saved registers and nested calls in both directions.
- [ ] Add call clobbers and frame management, then implement spill slots and reloads. Force pressure across calls, loops and cyclic phi copies. Test stack guards and preserved registers.
- [ ] Compile one real Doom column routine from the pinned project sources. Record the first unsupported operations and use them to prioritize globals, narrow loads or other missing features.

**Exit when** mixed callers and callees match GCC and independent references, including forced spills. Document remaining ABI limits. The functional interpreter uses a host list for register frames, so physical register-window behavior still needs a board test.

## 4. Test mixed builds offline

The RAM1 leaf experiment can start after step 1. Keep the original application sources and production toolchain in the separate i960 project.

1. **RAM1 staging.** In a scratch build of `rtems/accele160/doom_ram/runner.c`, compare the original GCC loop, an extracted GCC helper and the same helper built by IR960. Copy all 16 odd staging pages and chain the checksum across pages. Keep barriers, cache handling, frame publication, ACK and STOP in GCC. Compare every staged byte, checksum, sequence and stop outcome with identical settings.
2. **Doom.** Swap one renderer symbol at a time. Verify the link map and replay the same WAD and inputs as the GCC control. Require 168/168 matching frame hashes, then 2,000/2,000 on the seeded walk. Record whole-frame instructions, loads, stores and image size. Investigate the first differing frame before tuning.
3. **RTEMS and PCI.** Compare a real ready-mask or ring calculation with inlined GCC as well as a separate GCC function. Check empty, full, wraparound and priority boundaries. Exercise the existing emulated transport and save/load tests if the changed path participates. Leave interrupt entry, atomics and device ownership with GCC.

**Exit when** a mixed image passes its workload checks and has a measurable whole-workload benefit worth taking to hardware. Archive compiler revisions, flags, input hashes, link map, disassembly, exact outputs and rollback build.

## 5. Qualify on the AcceleRAID 160

- [ ] On a separately authorized card session, alternate GCC and mixed RAM-loaded images on the same 80960RS. Hold cache map, inputs, frame interval, transport, checksum policy and logging fixed.
- [ ] Report repeated timings and run-to-run spread, card-produced FPS separately from browser delivery, and all correctness and STOP/drain checks. Repeat long enough to expose stalls.

**Adopt only** the tested substitution if it preserves outputs and improves the chosen metric beyond run-to-run variation. Keep a GCC-only build available. General C/C++ support, a complete RTEMS rebuild and flash deployment remain outside this first release.
