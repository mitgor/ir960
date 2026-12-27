# IR960 — experimental i960 backend for FTLC

IR960 compiles selected freestanding C functions to native i960 assembly. The first target is the Intel 80960RS in the Mylex AcceleRAID 160. Patched GCC remains the production compiler.

**[Development roadmap](ROADMAP.md)** · [Backend](ir960.py) · [Benchmark data](results.json)

## Try the backend

With Python 3.9 or newer, run these commands from this repository. No board, Docker, FTLC checkout or sibling repository is needed for this check.

```sh
python3 ir960.py tests/kernels.ir ring_space:iii
python3 -m unittest discover -s tests -v
```

The first command prints assembly for one function. The tests reproduce the assembly hash of all seven baseline exports and check rejection of a wrong pointer signature. [The fixture](tests/kernels.ir) contains only the export bodies from the recorded FTLC output. Its file hash differs from that of the complete `input.ir`. Run the full benchmark below to test execution.

## How it works

The build uses [FTLC 0.4.28](https://github.com/rysana-os/ftlc/tree/17864652475cad8da4daf2b5b71571fd75eecd27) for C parsing and optimization. It uses the wasm32 reactor frontend configuration to get 32-bit pointers, then translates exported SSA functions directly into i960 assembly before WebAssembly code generation. The [small printer patch](volatile.patch) keeps volatile word access kinds and widths visible. The benchmark uses external i960 ELF binutils and the bundled [functional interpreter](i960fast.py). There is no WebAssembly runtime on the card.

## Measured results

[Raw results and hashes](results.json) from 2026-12-27. Each configuration passed 540 differential checks against Python reference outputs, including 16 invocations through a separately compiled [GCC caller](caller.c). GCC 3.3.6 (patched3) uses `-mrp -ffreestanding`. The hot configuration adds `-funroll-loops` to `-O2`. IR960 uses FTLC `-O2`. Counts include function entry and return. A negative delta means fewer executed i960 instructions than hot GCC.

| Standalone workload | GCC O2 | GCC hot | IR960 | vs hot |
|---|---:|---:|---:|---:|
| FNV, 64,768 bytes | 388,620 | 242,891 | 242,893 | +2 instructions |
| Byte copy and FNV, 64,768 bytes | 518,156 | 323,851 | 388,621 | +20.00% |
| Indexed light lookup column, 200 pixels | 1,807 | 1,362 | 1,510 | +10.87% |
| Lowest ready bit, 161 masks | 3,602 | 3,602 | 2,866 | −20.43% |
| Ring space, 256 calls | 2,304 | 2,304 | 1,024 | −55.56% |
| 16 volatile 4 KiB page copies | 65,648 | 50,224 | 49,248 | −1.94% |
| Same pages with per-page FNV | 295,024 | 282,768 | 278,672 | −1.45% |

The seven functions span 880 bytes with IR960, 34.5% less than hot GCC (1,344 bytes) and more than GCC O2 (528 bytes). This includes alignment up to the shared caller. The ring helper saves five instructions per invocation, mostly GCC leaf entry/return overhead. Inlining can eliminate this advantage. Scaled addressing and displacement folding avoid separate address arithmetic on the page paths.

The [workloads](kernels.c) are stand-alone approximations. The word loops model the inner loops of the i960 project’s RAM1 runner, using independent seeds and destinations. The mask and ring tests are synthetic. These measurements omit PCI stalls, cache timing, scheduling, register-window spills and actual gameplay. They establish neither FPS nor full RTEMS compatibility. Keep production GCC unchanged. See the [integration plan](ROADMAP.md#4-test-mixed-builds-offline) for a matched runner comparison.

## Scope

IR960 accepts explicitly named scalar leaf functions with up to eight 32-bit arguments (i for word, p for pointer), register returns and a limited set of integer, memory and branch operations. It handles phi copies, register interference, loops, constant hoisting, indexed addressing and bit branches. It assumes all internal i64 values are address calculations or intermediates that can be narrowed without changing results. The textual IR cannot enforce that assumption. Use only audited freestanding kernels. Genuine 64-bit arithmetic, atomics, floating point, globals, calls out, spilling, exceptions and general C or C++ ABI compatibility remain unsupported. The printer exposes the same internal operations for some atomic and volatile references. Never use this backend for synchronization.

## Reproduce on the Apple silicon development Mac

The full comparison needs Python 3, PyPy 3, Git, Docker with the local images `alpine:3.22` (arm64) and `i960-repro-toolchain:22.04` (amd64), and the i960 reproduction workspace. It uses `$I960_WORK/tc/patched3/bin` for GCC and binutils and `$I960_WORK/var` for output. See the source project notes below for the toolchain configuration.

If the FTLC checkout and bootstrap are missing, prepare them once in that workspace.

```sh
export I960_WORK="$HOME/Documents/i960-doom-repro-20261129"
export FTLC_SOURCE="$I960_WORK/src/ftlc"
mkdir -p "$I960_WORK/src" "$I960_WORK/var"
git clone https://github.com/rysana-os/ftlc.git "$FTLC_SOURCE"
curl -fLsS https://rysana.com/ftlc/releases/0.4.28/ftlc-a64-linux -o "$FTLC_SOURCE/ftlc-a64-linux"
```

Run the full benchmark from this repository and compare the report with the baseline.

```sh
set -o pipefail
./run.sh | diff -u results.json -
```

An exact match produces no diff. The script archives the pinned commit, checks the bootstrap against that commit's checksum, applies the patch to the temporary copy and builds the modified compiler. Both build containers run without networking. The printed local directory holds the complete IR, assembly, ELF, disassembly and JSON. Keep generated builds outside Git. Review any assembly changes against the execution results before updating the baseline and its test fixture. To try another kernel, add its ABI to the exports in run.sh, add its C definition to kernels.c and supply a reference test in bench.py.

## Source and attribution

The initial commit preserves the exact `toolchain/ir960` tree from `i960-rtems` commit `86bc7e6f72d7a6342aad7630010fc2797691c8e9`. The interpreter comes from `docs/research/i960-doom-offline-profiler/tools/i960fast.py` at the same revision. The original workspace notes are in `docs/research/i960-doom-offline-profiler/MAC-REPRODUCTION-20261129.md` and the runner is in `rtems/accele160/doom_ram/runner.c` there. The upstream [FTLC license](FTLC-LICENSE) accompanies the printer patch.
