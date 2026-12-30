# Which IR960 ideas transfer to FTLC on Apple Silicon?

[Documentation](README.md) · [Probe](../experiments/jt/apple/probe.c) · [JT policies](i960/optimization.md)

The separate FTLC branch `a64-packed-byte` at `2dd91f6` implements the first idea from this study. IR960 still uses the original pinned FTLC revision. An overlap-aware copy loop remains a candidate for a separate experiment.

## Upstream submission candidate

The separate FTLC branch `apple-silicon-packed-loads`, commit `54abb9c`, is based directly on FTLC 0.4.28. It uses the existing IR Replacer, tests shared shifts and incorrect lane scales, and includes a standalone benchmark independent of IR960. The pinned IR960 frontend remains unchanged.

For the revised patch, 30 measured native rounds on the same M4 Max gave 20.535 → 11.659 ms for a packed gather and 43.046 → 35.644 ms for dependent reads at `-O3`. The control used direct byte loads and stayed within 0.1%. Two successive macOS self-builds with the same output basename matched byte for byte. Run `python3 tests/a64-packed/run.py "$ORIGINAL" "$PATCHED" measurements.json --rounds 30` from that FTLC branch.

An independent 20-round run of the earlier codec harness using the revised compiler measured 34.853 → 31.928 ms for compression and 44.589 → 43.639 ms for decompression at `-O3`. Compressed sizes and CRCs matched all four reference members. Each benchmark has its own binary and timing distribution.

## Initial native packed-byte benchmark

Both native compilers ran on an Apple M4 Max under macOS 27.2.1. The optimized A64 pipeline replaces eligible packed unsigned word reads with a byte load at the same program point. Both 32-bit and 64-bit index probes emitted one indexed LDRB before return. The tests cover all 4,096 positions, a store through an alias, volatile and atomic reads, mismatched indices and a word with multiple uses.

Median milliseconds per batch over 20 alternating rounds, after two warm-ups. The codec uses the four 4 KiB inputs and [fixed-block implementation](../ports/rtems/gzip/codec.c) from the i960 studies.

| Batch | Original -O2 | Patched -O2 | Original -O3 | Patched -O3 |
|---|---:|---:|---:|---:|
| Gather | 20.311 | 11.592 | 20.281 | 11.549 |
| Dependent reads | 42.597 | 35.299 | 42.575 | 35.179 |
| Encode | 34.936 | 32.063 | 34.806 | 31.826 |
| Decode | 44.661 | 43.711 | 44.514 | 43.665 |

The combined executable's code section shrank from 11,408 to 10,976 bytes. Compile and link times changed by less than 1%. All four compressed sizes and CRCs matched the i960 references. The decode change was small, and the inputs fit in cache. Results apply to these workloads on this machine.

With a retained RTEMS gzip build, use the [input generator](../experiments/jt/apple/inputs.py) to check the corpus and codec hashes. The native driver, build details and raw measurements live in `tests/a64-packed/` on the separate FTLC branch.

```sh
PYTHONPATH=. python3 experiments/jt/apple/inputs.py "$RTEMS_BUILD" "$CODEC"
python3 "$FTLC_BRANCH/tests/a64-packed/run.py" "$ORIGINAL" "$PATCHED" local.json --codec "$CODEC" --rounds 20
```

## Initial native check

I built the pinned FTLC revision `17864652475cad8da4daf2b5b71571fd75eecd27` for the `a64-macos` target with the local Linux arm64 GCC 15 toolchain, compiled the probe at `-O3` and ran its arm64 Mach-O executable on an Apple M4 Max. The cross-compiler build substituted a no-op for the host-only x86 pause builtin in the compiler's task queue. The target backend and probe used the original source. All 64 byte positions and match distances 1 through 8 passed. That initial check used the original optimizer.

| Probe | Observed code with otool | Opportunity |
|---|---|---|
| Packed unsigned word and variable byte lane | Six operations before return, including a word load, two logical right shifts, one left shift and two masks | The equivalent byte expression emitted just one indexed LDRB before return. Fold only ordinary little-endian reads. Preserve volatile and atomic width, address evaluation and any other uses of the word. |
| Forward match | Two ordered LDRB/STRB pairs per main iteration | Check bounds and distance before widening. Distances below the group width can depend on bytes just written. Keep the scalar path or synthesize the repeating pattern. |
| Conditional choice | CMP and CSEL with a materialized constant | Existing selection already covers this case. |

These are static code-generation observations. The byte expression was written separately to establish the attainable instruction sequence. With a matching macOS FTLC, run `ftlc -O3 experiments/jt/apple/probe.c -o build/probe`, then `build/probe` and `otool -tvV build/probe`.

## Transfer assessment

| IR960 work | What to reuse in FTLC |
|---|---|
| Addressing, pointer induction, unrolling, spills and scheduling | Reuse the competing loop forms and regression tests. FTLC's [A64 backend](../vendor/ftlc/src/arch/a64/codegen.cpp) already supports scaled and post-indexed accesses, pair operations and bit branches. Price these with native measurements including register pressure. |
| Constant folding, branch layout, conditional updates and code placement | Extend the existing [optimization pipeline](../vendor/ftlc/src/ir/pipeline.cpp), [profile checks](../vendor/ftlc/src/ir/profile.cpp) and [CFG](../vendor/ftlc/src/ir/cfg.cpp). Compare code size and hot-path timing on independent inputs. JT cache offsets and stall estimates are machine-specific. |
| Aligned fills, copy grouping, bit arithmetic and fixed-point math | Inspect existing [store merging](../vendor/ftlc/src/ir/storemerge.cpp) and loop vectorization. The [target settings](../vendor/ftlc/src/targets.h) give A64 a 128-bit vector width. Several SLP paths are x86-only. Test native vector costs and signed rounding before extending them. |
| CRC, fixed Huffman tables, early match rejection and Doom's lighting, span and visibility caches | Reuse algorithms in libraries or applications with explicit data contracts. The reviewed register bindings, map profiles, projection assumptions and tables have no general C-language guarantee. |
| RTEMS kernel, resident compiler, MMIO and ABI work | Reuse negative tests, mixed-compiler round trips, reproducibility checks and separate code-size and timing reports. The i960 register windows, ILP32 assumptions, loader and RTEMS paths remain platform specific. |

An upstream evaluation should include alternate compilers, volatile and aliased inputs, partial tails, code size and compile time, plus native elapsed time across more than one Apple CPU. The i960 emulator cannot answer those questions.
