# IR960 compiler workspace

Start with the [compiler handoff](docs/compiler-handoff.md) and [roadmap](ROADMAP.md). Work from this repository's root. Check `git status -sb` and the FTLC pin before starting. On a prepared machine, `build/compiler-local.md` may contain optional offline paths. Keep them out of Git.

- Develop the freestanding compiler here. Keep changes independent of an RTEMS checkout, game sources, a board and any sibling repository.
- Use Doom only as a fixed, optional compiler benchmark. Reduce a performance issue to a small C or IR case, implement a general transformation and test unrelated inputs. Keep application names, digests and custom assembly out of production passes.
- Leave the engine, datasets, playback, browser, transport, firmware and hardware sessions to their separate project. Run compiler checks locally. A request to benchmark the compiler does not authorize resetting a host or taking over a card.
- Preserve the i960 ABI, volatile order, alias safety, fail-closed validation and existing default output. Test experimental policies explicitly and retain a safe fallback.
- Run `python3 -m unittest discover -s tests` and `git diff --check`. Use the [measurement guide](docs/benchmarks.md) for additional checks. Report what actually ran, label historical data and record rejected changes. Keep any candidate that reduces median FPS on either fixed route out of the preferred configuration.
- Update the handoff and roadmap when the pin, supported features, evidence or open work changes. Preserve historical reports and keep generated builds private.
