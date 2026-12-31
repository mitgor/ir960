# Benchmarks and reproduction

[Documentation](README.md) · [Optimization history](improvements.md) · [Latest study](../results/ftlc058.md) · [Roadmap](../ROADMAP.md)

Begin with the [standalone compiler checks](compiler-handoff.md#first-checks). Use the [FTLC 0.5.5 comparison](../results/ftlc055.md) as the historical control for optional application tests. Keep benchmark sources, runtime, inputs and timing boundaries fixed when measuring a compiler change.

See the [i960 Doom benchmark guide](doom-benchmark.md) for the frozen inputs, offline replay, four-round comparison and hardware rate calculation. The [gzip harness](../ports/rtems/gzip/README.md) remains an independent compiler benchmark.

## Choose a test

| Command | What it exercises | Additional inputs |
|---|---|---|
| `python3 -m unittest discover -s tests` | Baseline assembly, rejection tests, compiler passes and tooling | Python, with Git for local repository checks |
| `bash experiments/ftlc058/verify.sh` | Pinned scalar exporter, assembly hash and 16,408 unsigned checks | Offline bootstrap, cached images and `I960_TC` |
| `bash experiments/jt/run.sh --jt` or `--jt-next` | Compiled kernels and JT probes | Built exporter, cached cross image and `I960_TC` |
| `./run.sh` | Seven kernels, assembly, linking and interpreter checks against two GCC controls | FTLC, PyPy, Docker images and cross-toolchain |
| `./run.sh --study` | Unroll policies, calls, spills, mixed runner and save tests | [RAM1 and SAV1 inputs](../results/README.md#reproduce-the-study) |
| `./run.sh --engine` | Selected engine and newlib functions | [Prepared v20 workspace](../results/engine.md#reproduce-offline) |
| `./run.sh --swift` | Historical chain through the Swift experiment | v20 plus [headers and replay inputs](../results/top10.md#verification-and-reproduction) |

The [full switch index](improvements.md#all-studies-in-order) links intermediate reports and raw data. The build directory printed on stderr retains generated code, maps, object files and measurements. Keep it outside Git.

## How to read the numbers

- **Instructions** count guest operations executed by [i960fast.py](../i960fast.py). The instruction and data cache counters are model events. Their sum gives no weighting to stall costs.
- **Whole replay** includes automap frames. **Renderer** measures the view routine. **Complete 3D frame** selects frames calling that routine and counts game logic, rendering, HUD and presentation for the whole frame.
- **Emulator FPS** in the [0.5.5 study](../results/ftlc055.md) divides selected frames by their summed elapsed host time in each trial. The report takes the median of four trials in balanced order. Timing includes frame hashing. PyPy compilation and host scheduling can affect it.
- **Memory** reports the linked image with alignment gaps, separately from the guest heap. Instruction count can fall while code grows.

The 0.5.5 protocol excludes eight warm-up frames and selects 750 views from the 2,000-frame script and 413 from the 640-frame script. [Frame selection](../experiments/views/profile.py) and [the comparison driver](../experiments/ftlc055/record.py) define the measurement. These are development routes. The historical [lighting profile](../experiments/swift/train.py) used both. Use held-out inputs to check generality.

The Doom benchmark uses pinned Freedoom data and a low-detail 160 × 168 logical viewport. Its mixed image includes application-specific optimizations. Report ordinary compiler output separately. The [board timings](../results/card055.md) include frame delivery. The [0.5.8 study](../results/ftlc058.md) compares generated code without repeating those timings.

## Measured results

The [original table](../results/current.json) from 2026-12-27 matches the [0.5.8 default run](../results/ftlc058/default.json) in counts, sizes and assembly hashes. Each configuration passed 540 differential checks against Python reference outputs, including 16 invocations through a separately compiled [GCC caller](../caller.c). GCC 3.3.6 (patched3) uses `-mrp -ffreestanding`. The hot configuration adds `-funroll-loops` to `-O2`. IR960 uses FTLC `-O2` and the adaptive unrolling policy. Counts include function entry and return. A negative delta means fewer executed i960 instructions than hot GCC.

| Standalone workload | GCC O2 | GCC hot | IR960 | vs hot |
|---|---:|---:|---:|---:|
| FNV, 64,768 bytes | 388,620 | 242,891 | 242,893 | +2 instructions |
| Byte copy and FNV, 64,768 bytes | 518,156 | 323,851 | 291,469 | −10.00% |
| Indexed light lookup column, 200 pixels | 1,807 | 1,362 | 1,285 | −5.65% |
| Lowest ready bit, 161 masks | 3,602 | 3,602 | 2,866 | −20.43% |
| Ring space, 256 calls | 2,304 | 2,304 | 1,024 | −55.56% |
| 16 volatile 4 KiB page copies | 65,648 | 50,224 | 41,056 | −18.25% |
| Same pages with per-page FNV | 295,024 | 282,768 | 270,480 | −4.35% |

The seven functions span 1,296 bytes with IR960, 3.57% less than hot GCC (1,344 bytes) and more than GCC O2 (528 bytes). This includes alignment up to the shared caller. The ring helper saves five instructions per invocation, mostly GCC leaf entry/return overhead. Inlining can eliminate this advantage. Scaled addressing and displacement folding avoid separate address arithmetic on the page paths.

The [workloads](../kernels.c) are stand-alone approximations. The word loops model the inner loops of the i960 project’s RAM1 runner, using independent seeds and destinations. The mask and ring tests are synthetic. These measurements omit PCI stalls, cache timing, scheduling, register-window spills and actual gameplay. They establish neither FPS nor full RTEMS compatibility. Keep production GCC unchanged. See the [integration plan](../ROADMAP.md#4-test-mixed-builds-offline) for a matched runner comparison.

## Reproduce on the Apple silicon development Mac

The full comparison needs Python 3, PyPy 3, Git, Docker with the local images `alpine:3.22` (arm64) and `i960-repro-toolchain:22.04` (amd64), and the i960 reproduction workspace. It uses `$I960_WORK/tc/patched3/bin` for GCC and binutils and `$I960_WORK/var` for output. See the [source project notes](https://github.com/mitgor/i960-rtems/blob/1b5617c57d8508073d1017426043f6e8870f1d66/docs/research/i960-doom-offline-profiler/MAC-REPRODUCTION-20261129.md) for the toolchain configuration. The prepared objects and Docker toolchain image are external dependencies. The standalone frontend build is independent.

Use the initialized submodule and set `FTLC_BOOTSTRAP` to a verified arm64 Linux bootstrap. Set `I960_WORK` to a directory containing `tc/patched3/bin` and a writable `var` directory. The kernel comparison needs no application sources.

```sh
set -o pipefail
./run.sh | diff -u results/ftlc058/default.json -
```

An exact match produces no diff. Set `IR960_UNROLL=2` for the original unroll decisions, `4` or `8` for larger bodies, or `a` for the default adaptive policy. The [initial report](../results.json) preserves the old IR hash. Its assembly hash still matches the factor-two fixture.

Run `./run.sh --engine` for the [eight-function engine benchmark](../results/engine.md). This uses the pinned local v20 Doom sources, newlib and Freedoom. It compares the original GCC build, the prior column substitution, three column policies in the wider IR960 build and matched GCC rebuilds with and without two runtime substitutions.

Run `./run.sh --study` for the kernel policies, mixed builds and application replays. See [additional local inputs and outputs](../results/README.md#reproduce-the-study). The script archives the pinned commit, checks the bootstrap against the pinned 0.5.8 or 0.4.28 checksums, applies the patch to the temporary copy and builds the modified compiler. Both build containers run without networking. The printed local directory holds the complete IR, assembly, ELF, disassembly and JSON. Keep generated builds outside Git. Review any assembly changes against the execution results before updating the baseline and its test fixture. To try another kernel, add its ABI to the exports in run.sh, add its C definition to kernels.c and supply a reference test in bench.py.
