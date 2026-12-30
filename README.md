# IR960

IR960 is an experimental compiler for selected freestanding C functions on Intel i960 processors. It takes optimized [FTLC](https://github.com/rysana-os/ftlc) intermediate representation, validates the requested functions and emits native i960 assembly. Its first target is the **80960RS** in the Mylex AcceleRAID 160.

[Documentation](docs/README.md) · [Compiler](docs/compiler.md) · [i960 architecture](docs/i960/architecture.md) · [Assembler](docs/i960/assembler.md) · [Optimization history](docs/improvements.md) · [Roadmap](ROADMAP.md)

IR960 builds freestanding code without an RTEMS checkout, headers or runtime. [RTEMS](ports/rtems/README.md) is an optional port and a test environment for [kernel functions](ports/rtems/nine/README.md), [gzip](ports/rtems/gzip/README.md) and the [self-hosted subset](ports/rtems/selfhost/README.md).

**Current development** · [80960JT optimization roadmap](ROADMAP.md#80960jt-speed-mode) · [Intel manual findings](docs/i960/optimization.md) · [Six gzip experiments](ports/rtems/gzip/study/README.md)

## Try the backend

With Python 3.9 or newer, try a recorded IR input. This path needs only Python and the IR960 files.

```sh
git clone https://github.com/mitgor/ir960.git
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

Run `python3 ir960.py --jt tests/kernels.ir copy_page:pp` to try the backend without a toolchain. The [JT guide](docs/compiler.md#jt-speed-mode) covers C input, ELF output and optional branch profiles. See the [initial measurements](results/jt.md), [copy and replay study](results/jt-replay.md), [JT cost study](results/jt-cost.md), [automatic code placement](results/jt-auto.md) and [data-cache results on both Doom routes](results/jt-data.md). The default assembly is unchanged.

For the Doom study, use `new` for general JT and `hybrid-auto` for Swift + JT. The [private data layout experiment](results/jt-data.md#preferred-layout-and-regression-check) is opt-in.

## What has been measured

The [FTLC 0.5.5 port](results/ftlc055.md) preserves both Doom medians below 300,000 instructions and adds checked tail calls and padding clears.
The [AcceleRAID 160 report](results/card055.md) covers physical gzip timings and a 32–33% gain in complete 3D FPS over unrolled GCC on both Doom routes.

The [FTLC 0.5.3 port](results/ftlc053.md) compares both exporters and optimized GCC on Doom, gzip and RTEMS.

The [seven standalone kernels](results/README.md) test the general backend. The separate [Doom studies](docs/improvements.md) combine 30 selected substitutions with reviewed assembly specializations and engine caches. The rest of the engine still uses GCC.

| Complete 3D frame | IR960 median instructions | Optimized GCC median | IR960 emulator FPS | GCC emulator FPS |
|---|---:|---:|---:|---:|
| Long route | 324,697 | 692,174.5 | 101.28 | 58.17 |
| Short route | 316,142 | 701,602 | 87.09 | 52.45 |

The GCC reference is patched3 GCC 3.3.6 at `-O2 -funroll-loops`. The [latest Doom study](results/swift.md) trained its lighting profile on both timed routes. FPS measures host interpreter throughput. Physical card performance remains unverified. Patched GCC remains the production compiler. See [reproduction requirements](docs/benchmarks.md) and [raw measurements](results/swift.json).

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
