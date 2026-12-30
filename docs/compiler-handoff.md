# Continuing IR960 development

[Home](../README.md) · [Roadmap](../ROADMAP.md) · [Compiler and ABI](compiler.md) · [Measurements](benchmarks.md) · [History](improvements.md)

Open the standalone **ir960** checkout as the workspace. The compiler targets freestanding C on the 80960RS with an 80960JT core. Its output is native assembly or a relocatable ELF object. Patched GCC remains the production reference. The compiler and its fast tests need no game, RTEMS source tree or board.

## Starting point

- [PR #2](https://github.com/mitgor/ir960/pull/2) merged the FTLC 0.5.5 work into `main` at `b5f2d07`. Use that revision for the previous compiler. The [0.5.5 report](../results/ftlc055.md) describes the tail-call, padding, arithmetic and validation changes.
- Branch `ftlc-0.5.8` carries the [0.5.8 port](../results/ftlc058.md). [ftlc.rev](../ftlc.rev) and the [submodule](../.gitmodules) pin `5028e2fc99af1d34d73efc2f833dcba5f1f20f1d`. The port accepts more unsigned interval expressions. The timed benchmark code stayed identical. There is no new FPS measurement for this port.
- The next task is the [first compiler experiment](../ROADMAP.md#next-compiler-experiments). Start with a synthetic reproducer and a differential test. Use the existing benchmark suite to assess generality. Application development stays in its own workspace.

## First checks

In a fresh workspace, clone with `git clone --branch ftlc-0.5.8 --recurse-submodules https://github.com/mitgor/ir960.git`. In an existing checkout, inspect the current branch and uncommitted changes first. From the repository root run the following.

```sh
git status -sb
git log -1 --oneline
git submodule status vendor/ftlc
python3 tools/check-ftlc.py --local vendor/ftlc
python3 ir960.py tests/kernels.ir ring_space:iii
python3 -m unittest discover -s tests
```

The local pin check compares the checkout to the recorded commit. Only the [online check](upstream.md) detects newer upstream work. Keep bootstrap binaries, generated objects and external corpus paths outside version control.

On the prepared development Mac see `build/compiler-local.md` if present. For another installation, follow [the build guide](compiler.md#build-paths). The following offline checks use a verified Linux bootstrap, cached Docker images and a cross-toolchain. Set `FTLC_BOOTSTRAP` to the bootstrap file and `I960_TC` to the directory containing `patched3/bin`.

```sh
export IR960_OFFLINE=1
bash experiments/ftlc058/verify.sh
bash experiments/jt/run.sh --jt
bash experiments/jt/run.sh --jt-next
git diff --check
```

The first command after the export builds the scalar exporter, checks the seven-kernel assembly hash and executes unsigned boundary cases. The next two generate, assemble and execute the seven kernels and additional JT probes. Use a fresh output directory for each comparison. The [optional integration check](../results/ftlc058.md#optional-integration-check) reuses external inputs. It does not time the workloads.

## Where a change belongs

| Layer | Entry points and constraints |
|---|---|
| FTLC | [Build](../tools/build-frontend.sh), [export patch](../export.patch), [volatile patch](../volatile.patch) and [C driver](../tools/compile-c.py). Patch an archived pinned tree. Keep upstream source clean. |
| Type and ABI checks | [Validator](../validate.py), [signatures](compiler.md#signatures). Distinguish i64 address values in SSA from i32 words. Pointers occupy one 32-bit i960 word. Reject unsupported escapes, observable wide results and unproved alignment. |
| Code generation | [Backend](../ir960.py), [spill path](../spill.py) and [module handling](../modules.py). Check simultaneous phi copies, call clobbers, stack alignment, argument registers and both GCC call directions. |
| Opt-in optimization | [JT](../jt.py), [patterns](../jt_patterns.py), [JT extensions](../jt_next.py), [data layout](../jt_data.py). Keep default output stable. Use [Intel references](i960/optimization.md) to motivate a change and measure its effect. |
| Assembly and validation | [ELF driver](../tools/ir960-cc), [assembler examples](i960/assembler.md), [interpreter](../i960fast.py), [kernel harness](../bench.py), [tests](../tests/). The interpreter measures guest work. Host wall time and physical timing have different meanings. |
| Optional ports | [RTEMS](../ports/rtems/README.md), [gzip](../ports/rtems/gzip/README.md) and [self-hosted subset](../ports/rtems/selfhost/README.md). Only the small C subset builds itself. The full FTLC and Python toolchain runs on the host. |

Use the [i960 Doom benchmark guide](doom-benchmark.md) for the exact protocol and [gzip study](../ports/rtems/gzip/study/README.md) for codec trials.

## Baselines and decisions to preserve

The [seven kernels](benchmarks.md#measured-results) isolate general code generation. Use patched3 GCC 3.3.6 at `-O2` and `-O2 -funroll-loops` for the historical controls. For application comparisons use the same inputs and link layout as the previous compiler with `-O3 -funroll-loops`. State which flags were used. Identify hand-specialized modules separately.

The following [0.5.5 emulator results](../results/ftlc055.json) are historical controls. I and D are mean modeled misses per complete 3D frame. FPS is host throughput. The [board runs](../results/card055.md) each have one timing sample per build and route, including transfer overhead.

| Route and build | Median instructions | I misses | D misses | Host FPS | Board FPS |
|---|---:|---:|---:|---:|---:|
| 640, IR960 mixed | 290,081 | 2,417.9 | 74,812.1 | 90.55 | 21.49 |
| 640, GCC | 691,459 | 3,113.6 | 115,807.3 | 53.15 | 16.18 |
| 2,000, IR960 mixed | 297,515 | 2,265.6 | 69,641.3 | 106.80 | 22.24 |
| 2,000, GCC | 678,211 | 3,068.7 | 113,097.7 | 58.39 | 16.80 |

Doom is a **fixed benchmark only**. All 29 general outputs are checked separately. The timed mixed image uses five directly, seven reviewed specializations, loop redirects and common supporting code. Its advantage cannot be attributed solely to general compiler passes. Preserve the shared span table without added padding. [Cache placement](../results/jt-balance.md) and [data offsets](../results/jt-offset.md) reduced misses but lost FPS. The latter report describes an idle-host retest.

For a new timed comparison, match frame hashes, exclude eight warm-ups and count the entire selected frames (413 and 750). Use four balanced paired rounds on an idle host. Record CPU share and elapsed time. Reject FPS losses on either route, retain medians below 300,000 and record both cache counters, size and memory deltas. If a candidate changes only unused objects, report that explicitly. Keep the 25 FPS system goal and transfer experiments outside the compiler roadmap.

The [same emulator study](../results/ftlc055.md#gzip-and-rtems) recorded 456,959 encode, 308,402 decode and 61,057 RTEMS instructions against 1,148,005, 940,226 and 79,535 for GCC respectively. Decode still incurred 15,699 D misses versus GCC's 11,875. Test general store and layout decisions on an independent corpus before drawing conclusions. Keep the reviewed gzip compatibility switch scoped to its harness.
