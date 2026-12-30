# Benchmarking IR960 with i960 Doom

[Compiler handoff](compiler-handoff.md) · [Benchmark index](benchmarks.md) · [Emulator study](../results/ftlc055.md) · [Card receipts](../results/card055.md) · [gzip benchmark](../ports/rtems/gzip/README.md)

Use this as a fixed application test after the [standalone compiler checks](compiler-handoff.md#first-checks). Keep Doom development in the i960 project. Changing the engine, asset, display transport, checksum interval, routes or clock creates a new experiment. Keep those results separate from a compiler comparison.

## What the controls mean

The reference is the mixed v20 engine with Freedoom 0.13.0, a 320 × 200 indexed display and a low-detail 160 × 168 logical viewport. Patched3 i960 GCC 3.3.6 uses `-O3 -funroll-loops` here. Earlier [Swift](../results/swift.md) results used `-O2 -funroll-loops`. The [JT comparison](../results/jt-data.md) includes additional GCC controls.

Use the names in the [timing driver](../experiments/ftlc055/time.sh).

| File | Meaning |
|---|---|
| `o3.o` | Frozen GCC control, SHA-256 `b171934243f135ea1517ddb8d1ada8d736c741e645590d4388a5b809741d78b1` |
| `sparse.o` | Previous IR960 control, shared span table without padding |
| `port.o` | Candidate mixed image. Both 0.5.5 and 0.5.8 produced `53373845903bfada447a9f0a8ff90ce528cc0f6804e3c5eac7868cf106d79aab` |

Compare all 29 general JT object files separately. The mixed image uses five directly, seven reviewed assembly specializations, three loop redirects and common supporting code. A compiler change can affect general objects without changing the timed image. Report that case as code identity and share samples for identical images. Avoid attributing the full mixed-image gain to the compiler.

## Check historical results without a toolchain

From the repository root, use Python 3 with assertions enabled. The first command checks the four completed card receipts and recalculates both rates. The second prints complete-frame statistics from the recorded emulator study. Both work offline without game data.

```sh
python3 experiments/ftlc055/card/doom/summary.py
python3 - <<'PY'
import json
with open("results/ftlc055.json") as f:
    study = json.load(f)
for route, item in study["doom"].items():
    for name, run in item["runs"].items():
        s = run["complete_3d"]
        print(route, name, s["frames"], s["median_steps"],
              s["imiss"] / s["frames"], (s["dmiss_rd"] + s["dmiss_wr"]) / s["frames"],
              s["median_host_fps"])
PY
```

| Route | Selected | Mixed / GCC median instructions | Mixed / GCC emulator FPS | Mixed / GCC card FPS |
|---|---:|---:|---:|---:|
| 640 | 413 | 290,081 / 691,459 | 90.55 / 53.15 | 21.49 / 16.18 |
| 2,000 | 750 | 297,515 / 678,211 | 106.80 / 58.39 | 22.24 / 16.80 |

These are historical samples with four emulator rounds and one complete board run per build and route. The [0.5.8 check](../results/ftlc058.md) established identical code without new timing.

## Replay the existing images offline

Use absolute paths. Set `STUDY` to a saved 0.5.5 study with `timed/{ld,nm,o3.o,sparse.o,port.o}` and the original traces. Set `I960_WORK` to the offline workspace containing `tc/patched3/bin` and `wad-pinned/freedoom1.wad`. The WAD SHA-256 is `7323bcc168c5a45ff10749b339960e98314740a734c30d4b9f3337001f9e703d`. The wrappers need Bash, Docker with the cached amd64 `i960-repro-toolchain:22.04` image and PyPy 3. No compiler rebuild is needed to time existing objects.

Use the profiler at i960 commit `86bc7e6f72d7a6342aad7630010fc2797691c8e9`. Set `I960_REPO` to the local repository containing that commit. Extract only the required tools into a new directory so other worktrees can remain in use. If a matching snapshot is already available, set `I960_ROOT` to that snapshot instead of extracting it.

```sh
set -euo pipefail
export IR960_OFFLINE=1 PYTHONPATH=. I960_WORK
mkdir -p build
work=$(mktemp -d "$PWD/build/doom.XXXXXXXX")
export I960_ROOT="$work/i960"
mkdir "$I960_ROOT"
git -C "$I960_REPO" archive 86bc7e6f72d7a6342aad7630010fc2797691c8e9 \
    docs/research/i960-doom-offline-profiler/tools | tar -xf - -C "$I960_ROOT"
cp "$STUDY"/timed/{ld,nm,o3.o,sparse.o,port.o} "$work/"
shasum -a 256 "$work"/*.o "$I960_WORK/wad-pinned/freedoom1.wad"
```

To compare a new compiler, copy the previous accepted `port.o` to `"$work/sparse.o"` and the newly linked candidate to `"$work/port.o"` **before timing**. Leave the GCC control unchanged. Rebuild candidates with the [matched build procedure](../results/ftlc055.md#reproduce-offline) using the prepared v20 sources and port inputs. For checking the current 0.5.8 pin against 0.5.5, use the [identity check](../results/ftlc058.md#optional-integration-check). The identity check intentionally stops on a difference. Review changed IR, generated objects, redirects, layout and direct tests before timing an intentional change.

```sh
bash experiments/ftlc055/time.sh "$work"
python3 -m experiments.ftlc055.doom_report "$work" > "$work/comparison.json"
```

The [reporter](../experiments/ftlc055/doom_report.py) also works directly on existing traces with `python3 -m experiments.ftlc055.doom_report "$STUDY/timed"`. It checks all four rounds, frame digests, selected IDs, ELF and control identity, repeated counts and cache model. A failed performance gate produces JSON and exits 1. Treat validation errors as invalid runs. Inspect `routes`, `runs`, `complete_3d`, `host_samples`, `text_bytes`, `linked_bytes` and `guest_heap`. Archive the directory outside Git with the compiler revision, host details, flags and input digests.

## Score a compiler change

1. Use [the 640-frame script](../experiments/three/route.txt) and the frozen profiler's `keys3.txt` for 2,000 frames. Require every frame to match the [pixel references](../results/pairs.json). Keep warm-up frames for validation. Exclude frames 1–8 from timing.
2. Select frames calling `R_RenderPlayerView`. Count all work in those frames, including logic, HUD and presentation. The [profiler](../experiments/views/profile.py) also prints renderer-only FPS. Use `complete_3d.median_host_fps` for the comparison.
3. For each trial divide selected frames by the sum of their complete-frame times in seconds. Use four fresh PyPy rounds, reversing order in rounds two and three. Record load, CPU share and individual rates. Retest a noisy comparison on an idle host.
4. Report median guest instructions, mean I misses, mean D read plus write misses, code and memory costs, and both complete-frame and full-window rates. The model uses a 16 KiB two-way I-cache, 4 KiB direct-mapped D-cache and 16-byte lines. These are modeled events.
5. Keep the existing selection if either route loses median complete-frame FPS or reaches 300,000 median instructions or more. Check independent inputs when any profile used the timed routes. An unchanged image establishes no speedup.

## Physical measurement boundary

For the archived card trials run `python3 experiments/ftlc055/card/doom/summary.py "$STUDY/timed"` to reconcile the intervals with original emulator traces. The first interval ends on frame 2. Use intervals ending on selected frame IDs for complete 3D FPS and all intervals ending on frames 9 through the end for full-window FPS. Delivery includes the PCI read, full-stage checksum and reference pixel check. It excludes browser delivery. Physical instruction and cache counters were unavailable.

[The hardware notes](../experiments/ftlc055/card/README.md) document offline payload construction and the original run conditions. Coordinate new board work separately in the i960 project. Preserve a matching serial control, hardware identity and image and boot records. Require successful returns, complete frame and WAD checks, and PCI restoration. Exclude interrupted receipts. Use only a free, exclusively owned card.
