# Benchmarks and reproduction

[Documentation](README.md) · [Optimization history](improvements.md) · [Latest study](../results/swift.md) · [Roadmap](../ROADMAP.md)

See the [FTLC 0.5.5 comparison](../results/ftlc055.md) for both Doom routes, gzip and RTEMS.

## Choose a test

| Command | What it exercises | Additional inputs |
|---|---|---|
| `python3 -m unittest discover -s tests` | Baseline assembly, rejection tests, compiler passes and tooling | Python, with Git for local repository checks |
| `./run.sh` | Seven kernels, assembly, linking and interpreter checks against two GCC controls | FTLC, PyPy, Docker images and cross-toolchain |
| `./run.sh --study` | Unroll policies, calls, spills, mixed runner and save tests | [RAM1 and SAV1 inputs](../results/README.md#reproduce-the-study) |
| `./run.sh --engine` | Selected engine and newlib functions | [Prepared v20 workspace](../results/engine.md#reproduce-offline) |
| `./run.sh --swift` | Full chain to the latest linked experiment | v20 plus [headers and replay inputs](../results/top10.md#verification-and-reproduction) |

The [full switch index](improvements.md#all-studies-in-order) links intermediate reports and raw data. The build directory printed on stderr retains generated code, maps, object files and measurements. Keep it outside Git.

## How to read the numbers

- **Instructions** count guest operations executed by [i960fast.py](../i960fast.py). The instruction and data cache counters are model events. Their sum gives no weighting to stall costs.
- **Whole replay** includes automap frames. **Renderer** measures the view routine. **Complete 3D frame** selects frames calling that routine and counts game logic, rendering, HUD and presentation for the whole frame.
- **FPS** in the latest study divides selected frames by their summed elapsed host time in each trial. The report takes the median of six trials in balanced order. Timing includes frame hashing. PyPy compilation and host scheduling can affect it.
- **Memory** reports the linked image with alignment gaps, separately from the guest heap. Instruction count can fall while code grows.

The latest timing excludes eight warm-up frames. It selects 750 views from the 2,000-frame script and 413 from the 640-frame script. [Frame selection and timing](../experiments/views/profile.py) and [link and replay checks](../experiments/swift/record.py) keep the builds comparable. The [lighting profile](../experiments/swift/train.py) used both timed routes. On the long route the median cleared the target by 303 instructions, while the 90th percentile remained 474,669. GCC still had the smallest linked footprint.

The engine uses the pinned Freedoom data and low-detail 160 × 168 logical viewport. All 3,320 visible hashes across four scripts matched in the latest study. This checks visible output on those inputs. Hidden state, other maps, card timing, PCI stalls and firmware behavior require independent tests.

## Measured results

[Current results and hashes](../results/current.json) from 2026-12-27. Each configuration passed 540 differential checks against Python reference outputs, including 16 invocations through a separately compiled [GCC caller](../caller.c). GCC 3.3.6 (patched3) uses `-mrp -ffreestanding`. The hot configuration adds `-funroll-loops` to `-O2`. IR960 uses FTLC `-O2` and the adaptive unrolling policy. Counts include function entry and return. A negative delta means fewer executed i960 instructions than hot GCC.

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

The full comparison needs Python 3, PyPy 3, Git, Docker with the local images `alpine:3.22` (arm64) and `i960-repro-toolchain:22.04` (amd64), and the i960 reproduction workspace. It uses `$I960_WORK/tc/patched3/bin` for GCC and binutils and `$I960_WORK/var` for output. See the [source project notes](https://github.com/mitgor/i960-rtems/blob/1b5617c57d8508073d1017426043f6e8870f1d66/docs/research/i960-doom-offline-profiler/MAC-REPRODUCTION-20261129.md) for the toolchain configuration. The prepared objects and Docker toolchain image are external dependencies. This historical workflow uses its own FTLC checkout and bootstrap. The standalone frontend build is independent.

If the FTLC checkout and bootstrap are missing, prepare them once in that workspace.

```sh
export I960_WORK="$HOME/Documents/i960-doom-repro-20261129"
export FTLC_SOURCE="$I960_WORK/src/ftlc"
mkdir -p "$I960_WORK/src" "$I960_WORK/var"
git clone https://github.com/rysana-os/ftlc.git "$FTLC_SOURCE"
curl -fLsS https://rysana.com/ftlc/releases/0.5.5/ftlc-a64-linux -o "$FTLC_SOURCE/ftlc-a64-linux"
```

Run the full benchmark from this repository and compare the report with the baseline.

```sh
set -o pipefail
./run.sh | diff -u results/current.json -
```

An exact match produces no diff. Set `IR960_UNROLL=2` for the original unroll decisions, `4` or `8` for larger bodies, or `a` for the default adaptive policy. The [initial report](../results.json) preserves the old IR hash. Its assembly hash still matches the factor-two fixture.

Run `./run.sh --engine` for the [eight-function engine benchmark](../results/engine.md). This uses the pinned local v20 Doom sources, newlib and Freedoom. It compares the original GCC build, the prior column substitution, three column policies in the wider IR960 build and matched GCC rebuilds with and without two runtime substitutions.

Run `./run.sh --study` for the kernel policies, mixed builds and application replays. See [additional local inputs and outputs](../results/README.md#reproduce-the-study). The script archives the pinned commit, checks the bootstrap against the pinned 0.5.5 or 0.4.28 checksums, applies the patch to the temporary copy and builds the modified compiler. Both build containers run without networking. The printed local directory holds the complete IR, assembly, ELF, disassembly and JSON. Keep generated builds outside Git. Review any assembly changes against the execution results before updating the baseline and its test fixture. To try another kernel, add its ABI to the exports in run.sh, add its C definition to kernels.c and supply a reference test in bench.py.
