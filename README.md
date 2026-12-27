# IR960 — experimental i960 backend for FTLC

This proof of concept uses [FTLC 0.4.28](https://github.com/rysana-os/ftlc/tree/17864652475cad8da4daf2b5b71571fd75eecd27) for C parsing and optimization. It uses the wasm32 reactor frontend configuration to get 32-bit pointers, then translates exported SSA functions directly into i960 assembly before WebAssembly code generation. The [small printer patch](volatile.patch) keeps volatile word access kinds and widths visible. The prototype uses the project's i960 ELF assembler, linker and [functional interpreter](../../docs/research/i960-doom-offline-profiler/tools/i960fast.py). There is no WebAssembly runtime on the card.

## Measured results

[Raw results and hashes](results.json) from 2026-12-27. Each configuration passed 540 differential checks against Python reference outputs, including 16 invocations through a separately compiled [GCC caller](caller.c). GCC is patched3 3.3.6 with -mrp -ffreestanding. The hot configuration adds -funroll-loops to -O2. IR960 uses FTLC -O2. Counts include function entry and return. A negative delta means fewer executed i960 instructions than hot GCC.

| Standalone workload | GCC O2 | GCC hot | IR960 | vs hot |
|---|---:|---:|---:|---:|
| FNV, 64,768 bytes | 388,620 | 242,891 | 242,893 | +2 instructions |
| Byte copy and FNV, 64,768 bytes | 518,156 | 323,851 | 388,621 | +20.00% |
| Indexed light lookup column, 200 pixels | 1,807 | 1,362 | 1,510 | +10.87% |
| Lowest ready bit, 161 masks | 3,602 | 3,602 | 2,866 | −20.43% |
| Ring space, 256 calls | 2,304 | 2,304 | 1,024 | −55.56% |
| 16 volatile 4 KiB page copies | 65,648 | 50,224 | 49,248 | −1.94% |
| Same pages with per-page FNV | 295,024 | 282,768 | 278,672 | −1.45% |

The seven linked functions occupy 528, 1,344 and 880 bytes respectively, counting alignment up to the shared caller. The ring helper saves five instructions per invocation, mostly GCC leaf entry/return overhead. Inlining can eliminate this advantage. Scaled addressing and displacement folding avoid separate address arithmetic on the page paths.

The [workloads](kernels.c) are stand-alone approximations. The word loops model the [runner](../../rtems/accele160/doom_ram/runner.c) inner loops, using independent seeds and destinations. The mask and ring tests are synthetic. These measurements omit PCI stalls, cache timing, scheduling, register-window spills and actual gameplay. They establish neither FPS nor full RTEMS compatibility. Keep production GCC unchanged. A useful next experiment would compare the page kernels in the linked RAM1 runner under identical ACK and staging policies.

## Scope

IR960 accepts explicitly named scalar leaf functions with up to eight 32-bit arguments (i for word, p for pointer), register returns and a limited set of integer, memory and branch operations. It handles phi copies, register interference, loops, constant hoisting, indexed addressing and bit branches. It assumes all internal i64 values are address calculations or intermediates that can be narrowed without changing results. The textual IR cannot enforce that assumption. Use only audited freestanding kernels. Genuine 64-bit arithmetic, atomics, floating point, globals, calls out, spilling, exceptions and general C or C++ ABI compatibility remain unsupported. The printer exposes the same internal operations for some atomic and volatile references. Never use this backend for synchronization.

## Reproduce on the Apple silicon development Mac

Use the existing project [reproduction workspace](../../docs/research/i960-doom-offline-profiler/MAC-REPRODUCTION-20261129.md), Docker with alpine:3.22 for arm64 and i960-repro-toolchain:22.04 for amd64, Python 3 and PyPy 3. The source checkout and bootstrap executable are local dependencies. To prepare them once on a fresh machine, run the following from the project root.

```sh
export I960_WORK="$HOME/Documents/i960-doom-repro-20261129"
export FTLC_SOURCE="$I960_WORK/src/ftlc"
git clone https://github.com/rysana-os/ftlc.git "$FTLC_SOURCE"
curl -fLsS https://rysana.com/ftlc/releases/0.4.28/ftlc-a64-linux -o "$FTLC_SOURCE/ftlc-a64-linux"
```

Run `toolchain/ir960/run.sh` from the repository root. The script archives the pinned commit, checks the bootstrap against that commit's checksum, applies the patch to the temporary copy and builds the modified compiler. Both build containers run without networking. The printed local directory holds the complete IR, assembly, ELF, disassembly and JSON. Only the small result file is tracked. To try another kernel, add its ABI to the exports in run.sh, add its C definition to kernels.c and supply a reference test in bench.py.
