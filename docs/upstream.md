# Tracking upstream FTLC

[Documentation](README.md) · [Compiler](compiler.md) · [Tests](benchmarks.md) · [Contributing](../CONTRIBUTING.md)

## Check for changes

The [checker](../tools/check-ftlc.py) compares [ftlc.rev](../ftlc.rev) to the default branch HEAD advertised by [rysana-os/ftlc](https://github.com/rysana-os/ftlc). It discovers the branch name, uses a 30-second timeout and leaves all refs, files and submodules untouched. It checks commit identity. Release assets, tags alone and unpublished changes are outside that comparison.

```sh
python3 tools/check-ftlc.py
python3 tools/check-ftlc.py --json
python3 tools/check-ftlc.py --local vendor/ftlc
```

| Exit | Meaning | Next action |
|---|---|---|
| 0 | Same commit | Keep the current baseline. |
| 1 | Different commit | Review the comparison link. The other commit can be older or divergent. |
| 2 | Lookup failed or invalid input | Check connectivity, Git and the local pin. |

Offline mode reads the HEAD of an existing local checkout. A pinned submodule normally matches even if GitHub has moved. Supply a newer local mirror to compare it without network access.

## Review a candidate

1. Work on a separate branch. Inspect changes to the IR printer, lowering, unrolling, optimizer, checksums and runtime. Keep the submodule and [revision file](../ftlc.rev) in sync. The current release is [0.5.8](https://github.com/rysana-os/ftlc/tree/5028e2fc99af1d34d73efc2f833dcba5f1f20f1d). See the [port and benchmark report](../results/ftlc058.md).
2. In a disposable archive, check [volatile.patch](../volatile.patch) first, then [export.patch](../export.patch) and [module.patch](../experiments/ten/module.patch) on top. Verify plain volatile word accesses are distinguishable from atomics, mutable external globals stay mutable and global and string bindings are printed.
3. Check bootstrap URLs in [the standalone build](../tools/build-frontend.sh) and the [historical reproduction instructions](benchmarks.md). Check the new checksums and license notices. Rebuild the exporter and inspect the IR before updating any reference.
4. Exercise [rejected inputs](../tests/reject.c), ABI calls, spills, aliases, edge lengths and the seven-kernel comparison. The fixture tests alone exercise saved IR. A new exporter needs fresh C inputs.
5. For module studies, review each changed body, ABI, symbol binding and late rewrite. Rebuild matched GCC controls and verify replay hashes. Preserve historical JSON with its original compiler identity. Record any new study separately.

To check the patches without executing a new compiler, use the following in a fresh shell with the candidate checked out in `vendor/ftlc`. The output is a temporary copy under build.

```sh
set -eu
mkdir -p build
trial=$(mktemp -d build/ftlc-review.XXXXXXXX)
git -C vendor/ftlc archive HEAD > "$trial/source.tar"
tar -xf "$trial/source.tar" -C "$trial"
patch -d "$trial" -p1 < volatile.patch
patch -d "$trial" -p1 < export.patch
patch -d "$trial" -p1 < experiments/ten/module.patch
patch -d "$trial" -p1 < ports/rtems/ten/layout.patch
```
