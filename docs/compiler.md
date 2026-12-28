# Compiler and ABI

[Documentation](README.md) · [Assembler](i960/assembler.md) · [FTLC updates](upstream.md) · [Benchmarks](benchmarks.md)

## Build paths

The backend runs from source with Python 3.9+ and the standard library. Run commands at the repository root.

```sh
python3 ir960.py tests/kernels.ir ring_space:iii
python3 ir960.py --help
```

The [fixture](../tests/kernels.ir) contains the original seven export bodies. It reproduces the original assembly with the baseline unroll decisions. Its input hash differs from a full frontend dump, which includes other functions.

To compile C, follow [the Docker quick start](../README.md#compile-c). The submodule supplies the original FTLC source. [The build script](../tools/build-frontend.sh) archives the pinned commit in a temporary directory, applies [volatile.patch](../volatile.patch), verifies the Linux bootstrap against the archived checksums, and runs [build-front.sh](../build-front.sh). The modified exporter lands in `build/ir960-front`. Its wasm32 reactor configuration provides the pointer layout. IR960 consumes SSA before WebAssembly emission. No WebAssembly runtime runs on the target.

On Linux arm64 or amd64, the native path can use the same bootstrap directly. It needs Git, Bash, Python, patch, tar and curl for the download. The Docker arm64 path is the measured setup. FTLC’s x86-64 bootstrap checks CPU features including AVX2, BMI2 and XSAVEOPT. Some emulators omit these features. On Apple silicon use the arm64 image.

```sh
git submodule update --init vendor/ftlc
./tools/build-frontend.sh --native
python3 tools/compile-c.py --native kernels.c ring_space:iii
```

For offline work, pre-load Alpine 3.22 if using Docker. Set `FTLC_SOURCE` to an existing Git checkout containing the [pinned commit](../ftlc.rev) and `FTLC_BOOTSTRAP` to a matching `ftlc-a64-linux` or `ftlc-x64-linux` file. The build also looks for that filename in FTLC_SOURCE. Both containers run with networking and pulling disabled. Rebuild after switching host architecture or frontend revisions.

## Signatures

Each export uses `name:arguments`. Follow the C prototype in declaration order. The backend accepts zero to eight scalar arguments and returns a word in g0 or void. It uses g0 through g7 for arguments. [Register map](i960/architecture.md#register-map)

| Signature | Meaning |
|---|---|
| `tick:` | No arguments |
| `ring_space:iii` | Three 32-bit words |
| `frame_fnv:pi` | Pointer, then word |
| `stage_frame:ppi` | Destination, source and length |
| `'doom_nl_memcpy:ppi->p'` | Return an original pointer argument unchanged. Quote the shell redirection character. |

FTLC can represent both pointers and wide integers as i64. You must identify pointer provenance. A matching width alone is insufficient. Verify struct packing, input bounds, aliasing and required alignment separately.

## Inspect the IR

```sh
python3 tools/compile-c.py --save-ir build/example.ir kernels.c ring_space:iii frame_fnv:pi > build/example.s
python3 ir960.py build/example.ir ring_space:iii
```

The driver accepts one C file and makes its directory available for local includes in Docker. The optional IR output must be a new file. Export names become FTLC linker exports. The generated definitions normally begin with `__ftl_export.`. The Python backend checks the entire batch before printing assembly. Redirecting shell output can still truncate an existing destination.

| Backend option | Use |
|---|---|
| `--internal` | Select a named definition directly after checking the export thunk and ABI. |
| `--import-word callee:pi` | Allow a matching direct call returning one word. Repeat for each allowed callee. See [call probes](../experiments/generate.py). |
| `--schedule` | Move an independent index update between byte loads while preserving memory order. |

Use these options on `ir960.py` with an IR dump. Set `IR960_UNROLL` on the **C** driver to a, 2, 4 or 8. Adaptive mode selects eight for eligible unit countdown loops and four for other eligible loops. It leaves loops already expanded four or eight times alone. [Policy comparison](../results/README.md#unrolling)

## Inside the backend

1. [validate.py](../validate.py) resolves exactly one definition. It checks signatures, operations, definitions, dominance, terminators, control-flow edges and phi inputs before discarding widths. Signed and unsigned wide comparisons need suitable extensions or a supported bounded induction proof.
2. [ir960.py](../ir960.py) folds low-word aliases and address expressions. Scaled indices, constant offsets and combined compare/branch forms avoid temporary instructions. Layout determines where control can fall through.
3. Liveness determines which values interfere. The allocator coalesces compatible copies, places values that survive calls in local registers and stages parallel argument or phi moves through a scratch register when a cycle requires it.
4. On register exhaustion, the scalar backend reparses the original text because the fast path modified its graph. [spill.py](../spill.py) assigns stack slots, stages phi inputs and rejects an extra frame larger than 4,032 bytes. Wide patterns cannot take this fallback.
5. The separate [module driver](../modules.py) handles reviewed globals, halfword accesses, fixed stack objects, selected callbacks, integer division and tail calls for pinned experiments. [Reviewed identities](../experiments/ten/reviewed.json) constrain the input and symbol bindings. The ordinary CLI does not enable these extensions.

## Wide values

For a signed 32 × 32 product followed by a constant arithmetic shift of 1 through 31 and truncation, `emul` writes an unsigned product to r12 and r13. For each negative input, subtract the other input from the high word. The backend then combines the shifted low word and the relevant high bits. A second pattern uses `ldl` and `stl` for a single-use 64-bit copy with only approved address additions in between. Both addresses must be 8-byte aligned.

## Rejected inputs

The scalar CLI excludes arbitrary 64-bit arithmetic, floating point, synchronization, globals, indirect calls, exceptions, variadics and aggregate arguments. The volatile patch gives scalar word accesses distinct `Syscall.volatile_read4` and `Syscall.volatile_write4` names. Legacy read4/write4 tags are ambiguous. Regenerate the IR when those appear. Atomic operations require separate semantics.

If a function fails, inspect the named block and instruction in the saved IR. Check the signature and thunk first, then compare the operation with the [negative cases](../tests/test_rejection.py). Keep unsupported functions in GCC. A changed module digest calls for fresh review of its code, bindings and layout.
