# Contributing to IR960

[Documentation](docs/README.md) · [Roadmap](ROADMAP.md) · [Benchmark guide](docs/benchmarks.md)

## Scope

Read the [compiler handoff](docs/compiler-handoff.md). Use Doom only as a fixed benchmark. Reduce observations to standalone tests and make compiler changes applicable to unrelated inputs. Keep engine, playback, transfer, browser and hardware changes in the platform project.

## Local checks

Run the fast suite from the repository root. The tests use saved IR, synthetic inputs and temporary files. Git-dependent checks skip when Git is unavailable.

```sh
python3 -m unittest discover -s tests -v
git diff --check
```

The [Linux workflow](.github/workflows/compiler.yml) runs the suite and compares all seven C exports with the saved assembly hash. For changes to the C exporter, also [build it](docs/compiler.md) and run the [kernel comparison](docs/benchmarks.md#reproduce-on-the-apple-silicon-development-mac) where the cross-toolchain is available. See [upstream maintenance](docs/upstream.md) before changing the FTLC pin.

## What to include

- For a new operation, add a minimal IR example, a failing case and checks for width, sign, register pressure and aliasing as applicable. Preserve atomic rejection and the order of volatile accesses.
- For an optimization, state the invariant, fallback and affected functions. Compare the same input against prior IR960 and optimized GCC. Distinguish compiler changes from application caches and hand-tuned assembly.
- For a replay, identify the engine, route, warm-up, data hashes, training inputs and timing boundaries. Report guest instructions and host FPS separately. Include code size, memory use and cache assumptions where relevant.
- Keep generated objects, game data, manual extracts and host-specific paths out of Git. Add a report and JSON under [results](results/) and update the [history](docs/improvements.md) when recording a study. Preserve previous measurements.

Use a pull request to describe the change, how to reproduce it, the checks performed and any gaps in coverage. Keep the general compiler usable without the benchmark workspace.
