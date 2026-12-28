# IR960 — experimental i960 backend for FTLC

IR960 compiles selected freestanding C functions to native i960 assembly. The first target is the Intel 80960RS in the Mylex AcceleRAID 160. Patched GCC remains the production compiler.

**[Development roadmap](ROADMAP.md)** · [Backend](ir960.py) · [GCC comparison](results/README.md) · [Top ten and emulator FPS](results/top10.md) · [Doom engine benchmark](results/engine.md) · [Raw study](results/study.json)

## Try the backend

With Python 3.9 or newer, run these commands from this repository. No board, Docker, FTLC checkout or sibling repository is needed for this check.

```sh
python3 ir960.py tests/kernels.ir ring_space:iii
python3 -m unittest discover -s tests -v
```

The first command prints assembly for one function. The tests reproduce the assembly hash of all seven baseline exports and check rejection of a wrong pointer signature. [The fixture](tests/kernels.ir) contains only the export bodies from the recorded FTLC output. Its file hash differs from that of the complete `input.ir`. Run the full benchmark below to test execution.

## How it works

The build uses [FTLC 0.4.28](https://github.com/rysana-os/ftlc/tree/17864652475cad8da4daf2b5b71571fd75eecd27) for C parsing and optimization. It uses the wasm32 reactor frontend configuration to get 32-bit pointers, then translates exported SSA functions directly into i960 assembly before WebAssembly code generation. The [FTLC patch](volatile.patch) distinguishes volatile accesses from atomic operations and lets the benchmark vary loop unrolling. Use this patched frontend only for IR export. The benchmark uses external i960 ELF binutils and the bundled [functional interpreter](i960fast.py). There is no WebAssembly runtime on the card.

## Doom on the i960 emulator

Run `./run.sh --swift` for the [325,000-instruction complete-frame study](results/swift.md). The latest opt-in build reached **324,697** instructions on the long route and **316,142** on the short route. It reduced linked memory by **3.23%** and lowered total modeled misses on both routes. Instruction misses rose. Both timed routes informed the lighting profile. The [six-round receipt](results/swift.json) compares FPS, memory and cache counters against previous IR960 and optimized GCC.

Run `./run.sh --slim` for the [smaller renderer and 325,000-instruction study](results/slim.md). IR960 reached medians of **339,483** and **333,566** instructions per complete 3D frame. Both remain above the target. The build reduced the linked memory footprint by **14.48%** and lowered total modeled cache misses on both routes. The [six-round results](results/slim.json) include FPS, memory usage and cache counters against both controls.

Run `./run.sh --lean` for the [350,000-instruction complete-frame study](results/lean.md). The previous opt-in IR960 build reached medians of **349,044.5** and **339,746** instructions on the long and short routes. The [six-round comparison](results/lean.json) includes complete-frame and renderer FPS, instruction counts, and modeled cache misses. Instruction and data-read misses fell, while write misses and memory use rose.

Run `./run.sh --fast` for the [375,000-instruction complete-frame study](results/fast.md). IR960 reached medians of **368,100.5** and **364,470** instructions on the long and short routes. The optional lighting and texture caches trade memory for fewer guest instructions. The [measurements](results/fast.json) include FPS, 90th percentiles and cache counters against both controls.

Run `./run.sh --median` for the [400,000-instruction complete-frame comparison](results/median.md). Median guest instructions per complete 3D frame fell to **397,795.5** on the long route and **392,057** on the short route. The [data](results/median.json) include per-frame counts and six emulator FPS trials each for the new build, previous IR960 and optimized GCC.

Run `./run.sh --frames` for the [complete 3D frame benchmark](results/frames.md). IR960 averages **369,110** and **396,862** instructions per complete 3D frame on the long and short routes, including game logic and presentation. The [results](results/frames.json) include six FPS trials per build and a separate instruction profile with opaque background reuse disabled.

Run `./run.sh --views` for the [3D rendering benchmark](results/views.md). IR960 averages **356,311** and **390,038** guest instructions per rendered view on the long and short routes. The [measurements](results/views.json) separate pure renderer time from complete 3D frames and compare six trials each against previous IR960 and optimized GCC.

Run `./run.sh --pairs` for the [paired-pixel renderer and automap benchmark](results/pairs.md). The combined build averages **198,720** i960 instructions per frame on the 2,000-frame route and **329,212** on the 640-frame route. The [measurements](results/pairs.json) isolate the compiler changes from the optional engine cache and include six emulator FPS trials per route for the combined build, prior IR960 and optimized GCC.

Run `./run.sh --cross` for the [next six optimizations and emulator FPS](results/cross.md). The [six trials per build and route](results/cross.json) compare the new build, the previous IR960 build and optimized GCC for the same 30 substitutions. The measurement combines each inlined function with its callers. These passes require the reviewed v20 compiler output.

Run `./run.sh --six` for the [six hot functions and emulator FPS](results/six.md). The [recorded trials](results/six.json) compare the same 30 substitutions using the previous IR960 build, the new passes, GCC for just these six and optimized GCC for all 30. The changes are opt-in and tied to reviewed compiler output for the offline v20 engine.

Run `./run.sh --four` for the [four renderer optimizations and emulator FPS](results/four.md). All ten functions in the second batch now execute fewer instructions than optimized GCC on both timed routes. The [measurements](results/four.json) isolate the four tuned functions and compare all thirty substitutions with GCC.

Run `./run.sh --next` to [profile and compile the second batch of ten](results/next.md). This comparison covers 28 engine functions and two newlib routines. It measures the incremental effect of the newest ten and the cumulative comparison with optimized GCC. The [full ranking and samples](results/next.json) include the 168- and 2,000-frame profile and timing trials on two routes.

Run `./run.sh --three` for the [first batch after tuning](results/three.md). IR960 now uses fewer instructions than optimized GCC in all ten profiled functions on both timed routes. The report separates the last three substitutions from the cumulative comparison of all twenty and includes [raw timing samples](results/three.json).

Run `./run.sh --tune` for the [automap and wall renderer study](results/tune.md). Both functions now use fewer instructions than optimized GCC on the long replay. The comparison includes a separate 512-frame route, direct line and wall tests, and host FPS measurements. The tuning is opt-in for these two reviewed functions.

The [top ten replay study](results/top10.md) profiles all remaining GCC code and compiles the ten busiest functions from six Doom translation units. With the earlier substitutions, the mixed engine now includes 18 IR960 game functions and two newlib routines. The report separates the effect of the new ten, the cumulative comparison against optimized GCC, and the host's measured emulator FPS.

Run `./run.sh --top10` with the offline prerequisites in the report. The [module driver](experiments/ten/lower.py) accepts reviewed FTLC bodies and named global bindings by digest. It adds halfword accesses, static data references, fixed stack objects, selected callbacks, integer division and tail calls for this experiment. The general CLI retains its narrower ABI.

## Measured results

[Current results and hashes](results/current.json) from 2026-12-27. Each configuration passed 540 differential checks against Python reference outputs, including 16 invocations through a separately compiled [GCC caller](caller.c). GCC 3.3.6 (patched3) uses `-mrp -ffreestanding`. The hot configuration adds `-funroll-loops` to `-O2`. IR960 uses FTLC `-O2` and the adaptive unrolling policy. Counts include function entry and return. A negative delta means fewer executed i960 instructions than hot GCC.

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

The [workloads](kernels.c) are stand-alone approximations. The word loops model the inner loops of the i960 project’s RAM1 runner, using independent seeds and destinations. The mask and ring tests are synthetic. These measurements omit PCI stalls, cache timing, scheduling, register-window spills and actual gameplay. They establish neither FPS nor full RTEMS compatibility. Keep production GCC unchanged. See the [integration plan](ROADMAP.md#4-test-mixed-builds-offline) for a matched runner comparison.

## Supported interface

Supply a signature for each named export. The supported ABI has zero to eight scalar arguments in `g0` through `g7`, with `i` for a 32-bit word and `p` for a pointer. Return a word in `g0` or return void. Append `->p` to return an original pointer argument unchanged, as in `'doom_nl_memcpy:ppi->p'`. The caller must correctly identify pointers because the wasm32 optimizer also uses `i64` for them. The backend checks the entire requested batch before writing assembly.

- Use `--internal` to select a named definition when FTLC emits an export thunk around it. Inspect the thunk and verify the ABI first.
- Allow a direct call with `--import-word callee:pi` for a word-returning callee taking a pointer and a word. FTLC needs a matching imported declaration. [The probe generator](experiments/generate.py) builds examples. Keep pointer provenance and the callee signature under review.
- Local registers hold values live across calls. When the register pool runs out, the backend gives each SSA value a stack slot and stages parallel phi copies. The extra frame is 64-byte aligned and limited to 4,032 bytes. This fallback favors correctness over speed.
- Two restricted patterns preserve both halves of a 64-bit value. A signed 32×32 product can be shifted right by a constant from 1 through 31 and truncated to a word. A single-use 64-bit load can feed a paired store with only address additions in between. The caller must guarantee 8-byte alignment on that path. Functions using these patterns reject register pressure that would require spills.
- The [validator](validate.py) accepts limited low-word operations and checks wide comparisons for supported extensions or bounded induction variables. Re-export old volatile IR with the current patch. Legacy `Syscall.read4` and `Syscall.write4` tags are ambiguous and rejected.

Use audited freestanding kernels. The CLI excludes general 64-bit arithmetic, synchronization, floating point, globals, indirect calls, variadic or aggregate arguments and exceptions. The separate module experiment above enables specific global references and callbacks only for the reviewed inputs.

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
./run.sh | diff -u results/current.json -
```

An exact match produces no diff. Set `IR960_UNROLL=2` for the original unroll decisions, `4` or `8` for larger bodies, or `a` for the default adaptive policy. The [initial report](results.json) preserves the old IR hash. Its assembly hash still matches the factor-two fixture.

Run `./run.sh --engine` for the [eight-function engine benchmark](results/engine.md). This uses the pinned local v20 Doom sources, newlib and Freedoom. It compares the original GCC build, the prior column substitution, three column policies in the wider IR960 build and matched GCC rebuilds with and without two runtime substitutions.

Run `./run.sh --study` for all policies, mixed builds and application replays. See [additional local inputs and outputs](results/README.md#reproduce-the-study). The script archives the pinned commit, checks the bootstrap against that commit's checksum, applies the patch to the temporary copy and builds the modified compiler. Both build containers run without networking. The printed local directory holds the complete IR, assembly, ELF, disassembly and JSON. Keep generated builds outside Git. Review any assembly changes against the execution results before updating the baseline and its test fixture. To try another kernel, add its ABI to the exports in run.sh, add its C definition to kernels.c and supply a reference test in bench.py.

## Source and attribution

The initial commit preserves the exact `toolchain/ir960` tree from `i960-rtems` commit `86bc7e6f72d7a6342aad7630010fc2797691c8e9`. The interpreter comes from `docs/research/i960-doom-offline-profiler/tools/i960fast.py` at the same revision. The original workspace notes are in `docs/research/i960-doom-offline-profiler/MAC-REPRODUCTION-20261129.md` and the runner is in `rtems/accele160/doom_ram/runner.c` there. The upstream [FTLC license](FTLC-LICENSE) accompanies the printer patch.
