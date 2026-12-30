# IR960

IR960 is an experimental compiler for selected freestanding C functions on Intel i960 processors. It takes optimized [FTLC](https://github.com/rysana-os/ftlc) intermediate representation, validates the requested functions and emits native i960 assembly. Its first target is the **80960RS** in the Mylex AcceleRAID 160.

[Documentation](docs/README.md) · [Compiler](docs/compiler.md) · [i960 architecture](docs/i960/architecture.md) · [Assembler](docs/i960/assembler.md) · [Optimization history](docs/improvements.md) · [Roadmap](ROADMAP.md)

IR960 builds freestanding code without an RTEMS checkout, headers or runtime. [RTEMS](ports/rtems/README.md) is an optional port and a test environment for [kernel functions](ports/rtems/nine/README.md), [gzip](ports/rtems/gzip/README.md) and the [self-hosted subset](ports/rtems/selfhost/README.md).

**Start here** · [Compiler session handoff](docs/compiler-handoff.md) · [Next compiler experiments](ROADMAP.md#next-compiler-experiments) · [FTLC 0.5.8 port](results/ftlc058.md)

Use this repository for compiler development. Doom is an optional fixed benchmark. The engine, browser, transport and board runtime are developed separately.

## Try the backend

With Python 3.9 or newer, try a recorded IR input. This path needs only Python and the IR960 files.

```sh
git clone --branch ftlc-0.5.8 https://github.com/mitgor/ir960.git
cd ir960
python3 ir960.py tests/kernels.ir ring_space:iii
python3 -m unittest discover -s tests
```

The first example returns `(tail - head - 1) & mask` in four instructions. [Follow it from C through the ELF disassembly](docs/i960/assembler.md#follow-one-function).

## Compile C

From the repository root, initialize the pinned frontend and build its patched IR exporter. This path uses Git, Bash, Python, patch, curl, tar and Linux containers on arm64 or amd64. The build downloads and checks the FTLC bootstrap unless a local copy is supplied.

```sh
git submodule update --init vendor/ftlc
docker pull alpine:3.22
./tools/build-frontend.sh
python3 tools/compile-c.py kernels.c ring_space:iii > build/ring.s
cat build/ring.s
# Optional, with i960-elf-as on PATH
tools/ir960-cc -o build/ring.o kernels.c ring_space:iii
```

See the [compiler guide](docs/compiler.md) for native Linux, offline use, signatures, unsupported inputs and debugging. [Check FTLC for changes](docs/upstream.md) with `python3 tools/check-ftlc.py`. The check leaves the pinned version untouched.

## Experimental 80960JT mode

Run `python3 ir960.py --jt tests/kernels.ir copy_page:pp` without a toolchain. The [JT guide](docs/compiler.md#jt-speed-mode) covers C input, ELF output, profiles and the experimental `--jt-next` option. See the [Intel manual findings](docs/i960/optimization.md) for the reasoning behind these passes.

## What has been measured

The [0.5.8 standalone comparison](results/ftlc058.md) covers seven kernels, with 540 checks per backend. Six use fewer instructions than patched GCC 3.3.6 at `-O2 -funroll-loops`. FNV costs two more instructions by default and one more in JT mode. Both IR960 modes span 1,296 bytes against 1,344 for unrolled GCC and 528 for plain `-O2`.

The [integration study](results/ftlc055.md) uses `-O3 -funroll-loops` for gzip, RTEMS and the fixed Doom benchmark. These workloads include reviewed specializations. The [hardware report](results/card055.md) and [emulator measurements](docs/compiler-handoff.md#baselines-and-decisions-to-preserve) cover different timing boundaries. The 0.5.8 port preserved the measured code.

[Run the fixed i960 Doom benchmark](docs/doom-benchmark.md) · [Reproduce gzip experiments](ports/rtems/gzip/README.md)

## Find your way around

| Task | Start here |
|---|---|
| Understand the compiler | [Validator](validate.py), [instruction selection and allocation](ir960.py), [stack fallback](spill.py), [reviewed modules](modules.py) |
| Look up a mnemonic | [Jx instruction index](docs/i960/instructions.md) and [Intel manuals](docs/i960/README.md) |
| Compare the optimizations | [Chronological guide with code and data](docs/improvements.md) |
| Reproduce an experiment | [Benchmark guide](docs/benchmarks.md), [interpreter](i960fast.py), [experiment drivers](experiments/) |
| Make a change | [Contributor guide](CONTRIBUTING.md) and [open work](ROADMAP.md) |

## License and origins

Original IR960 work is [MIT licensed](LICENSE). FTLC retains [its own notice](FTLC-LICENSE). See [sources and third-party material](NOTICE.md). This repository includes the experimental backend, patches, interpreter, tests, drivers and results. The cross-toolchain, prepared Doom workspace, game data and extracted Intel manual text stay outside the source tree.
