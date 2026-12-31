# IR960 documentation

[Project home](../README.md) · [Roadmap](../ROADMAP.md) · [Contributing](../CONTRIBUTING.md)

Begin with the [compiler handoff](compiler-handoff.md) for the active branch, offline checks, code map and benchmark decisions.

## Start with a working example

1. [Compile a freestanding C function](compiler.md) or use the checked-in IR fixture.
2. [Read the generated assembly](i960/assembler.md) and compare the four instruction encodings.
3. [Trace the backend](compiler.md#inside-the-backend) from SSA validation to register allocation.
4. [Run the tests and compare measurements](benchmarks.md) at the level your local tools support.

## Platform support

See the [Apple Silicon transfer assessment](apple-silicon.md) for native macOS probe results and potential FTLC improvements.

[Build freestanding ELF objects](../tools/ir960-cc) or [test the optional RTEMS 4.6.6 port](../ports/rtems/README.md). See the [JT roadmap](../ROADMAP.md#80960jt-speed-mode) for current work.

## Reference

| Guide | What it covers |
|---|---|
| [Compiler and ABI](compiler.md#signatures) | Export names, pointer signatures, direct calls, volatile accesses and rejection rules |
| [Architecture](i960/architecture.md) | 80960RS and JT, register windows, frames, condition codes, memory and caches |
| [Assembler](i960/assembler.md) | Syntax, address arithmetic, branches, directives, relocations and disassembly |
| [Instruction index](i960/instructions.md) | All 69 Jx instruction groups linked to Intel's reference pages |
| [Intel manual library](i960/README.md) | 16 source documents and a local Markdown converter |
| [FTLC maintenance](upstream.md) | Check upstream, review both patches and validate a prospective update |

## Application benchmarks

- [i960 Doom protocol, controls and replay commands](doom-benchmark.md)
- [gzip compression and decompression](../ports/rtems/gzip/README.md) and [optimization study](../ports/rtems/gzip/study/README.md)

## Experiments

The [optimization history](improvements.md) links each step to its source, report and JSON. Start with the [kernel comparison](../results/README.md), follow [the first mixed engine](../results/engine.md), or jump to [the 0.5.8 compiler verification](../results/ftlc058.md). The [measurement guide](benchmarks.md) explains the different denominators, external inputs and timing limits.

[Licensing and provenance](../NOTICE.md)
