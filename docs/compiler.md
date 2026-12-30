# Compiler and ABI

[Documentation](README.md) · [Assembler](i960/assembler.md) · [FTLC updates](upstream.md) · [Benchmarks](benchmarks.md)

## Build paths

The backend runs from source with Python 3.9+ and the standard library. Run commands at the repository root.

```sh
python3 ir960.py tests/kernels.ir ring_space:iii
python3 ir960.py --help
```

The [fixture](../tests/kernels.ir) contains the original seven export bodies. It reproduces the original assembly with the baseline unroll decisions. Its input hash differs from a full frontend dump, which includes other functions.

To compile C, follow [the Docker quick start](../README.md#compile-c). The submodule supplies the original FTLC source. [The build script](../tools/build-frontend.sh) archives the pinned commit in a temporary directory, applies [volatile.patch](../volatile.patch) and [export.patch](../export.patch), checks the Linux bootstrap against the archived 0.5.8 checksums or the [pinned 0.4.28 checksums](../tools/bootstrap-0.4.28.sha256), and runs [build-front.sh](../build-front.sh). The modified exporter lands in `build/ir960-front`. Its wasm32 reactor configuration provides the pointer layout. IR960 consumes SSA before WebAssembly emission. No WebAssembly runtime runs on the target.

On Linux arm64 or amd64, the native path can use the same bootstrap directly. It needs Git, Bash, Python, patch, tar and curl for the download. The Docker arm64 path is the measured setup. FTLC’s x86-64 bootstrap checks CPU features including AVX2, BMI2 and XSAVEOPT. Some emulators omit these features. On Apple silicon use the arm64 image.

```sh
git submodule update --init vendor/ftlc
./tools/build-frontend.sh --native
python3 tools/compile-c.py --native kernels.c ring_space:iii
```

For offline work, pre-load Alpine 3.22 if using Docker. Set `FTLC_SOURCE` to an existing Git checkout containing the [pinned commit](../ftlc.rev) and `FTLC_BOOTSTRAP` to a matching `ftlc-a64-linux` or `ftlc-x64-linux` file. The build also looks for that filename in FTLC_SOURCE. Both containers run with networking and pulling disabled. Rebuild after switching host architecture or frontend revisions.

### FTLC 0.5.8 exporter

The exporter uses the scalar optimizer from FTLC 0.5.8. It lowers residual switches to branches because IR960 cannot resolve FTLC's private switch tables from the text dump. Ordinary volatile words and atomics keep separate encodings. Unsupported IR still fails validation. See [measurements and limitations](../results/ftlc058.md).

Use `IR960_MODULES=1 tools/build-frontend.sh` to build `build/ir960-module-front` for the reviewed Doom modules. `IR960_RTEMS=1` also applies the i960 GCC record layout and writes `build/ir960-rtems-front`. Both variants keep external globals mutable across separately compiled units.

Direct `MustTail` calls need a reviewed import signature, at most eight register arguments, no active local frame and an immediate return of the result. Unsupported mandatory tail transfers fail compilation. Padding clears use zero-byte stores for runs up to 64 bytes in ordinary RAM. Bit fields retain byte masks. The [port tests](../experiments/ftlc055/probe.c) cover the RTEMS layout.

The scalar `--jt` path also accepts wide multiply, subtract and XOR chains ending only in low-word truncation. It walks phi inputs and consumers to exclude address use, shifts and high-word observations. The reviewed module path keeps its separate word ABI and body digest checks.

## JT speed mode

Use `--jt` to request the experimental [80960JT policies](../jt.py). They target the core integrated in the 80960RS. No OS, RTEMS files or board are needed to generate assembly. The default continues to optimize for the existing instruction-count benchmarks.

```sh
python3 ir960.py --jt tests/kernels.ir copy_page:pp
python3 tools/compile-c.py --jt kernels.c column:pppiii > build/column.s
tools/ir960-cc -o build/column.o --jt kernels.c column:pppiii
```

The [ELF driver](../tools/ir960-cc) uses `i960-elf-as` on PATH or the assembler specified by `I960_AS`. Set `IR960_NATIVE=1` for a native Linux exporter. `I960_TC` selects the local Docker cross-toolchain. The [old port command](../ports/rtems/ir960-cc) forwards arguments to the same executable.

- **Addressing.** Repeated accesses in a self-loop can use advancing pointers if an argument supplies the base, all incoming indices start at zero and the stride is a small positive constant. When two streams share an index, the backend retains scaled addressing so one increment serves both. The original loop counter and tail remain. The mode recognizes a single-use packed little-endian byte extraction and retains the original load position. It accepts a variable logical shift by `(i & 3) << 3`, whose maximum is 24. A volatile word read retains its width.
- **Scheduling.** Fill immediate load and multiply dependency gaps with independent word arithmetic. Never move a memory operation or cross a call or block boundary. Avoid extending the lifetime of an input used by crossed instructions.
- **Conditions.** Emit `sel<cc> 0,1,dst` for Boolean words. Use the false input first and true input second for value selection. Reuse an adjacent compare if its operands survive the select.
- **Layout.** Invert comparisons or bit branches when the true edge falls through. Each successor keeps its own phi copies. Optionally supply observed branch counts as described below.
- **Instruction choice.** Reviewed modules can request `Module(jt=True, extended=True)`. The mode keeps mask operations and individual argument moves instead of combining them into microcoded operations.
- **Registers.** Give multiply results early access to available scratch globals and avoid r3. Values live across calls stay in locals. On pressure the public scalar driver retries the original allocation before its existing stack fallback. Reviewed modules retain their explicit pressure failure.

### Experimental JT extensions

Use `--jt-next` in place of `--jt` with any of the three commands above. This enables JT and the [additional passes](../jt_next.py). Use the same `--profile` format for measured edge counts. With no profile the additional placement step leaves the order alone.

The allocator shares argument and return register preferences across compatible phi nodes. The backend groups hot edges, folds scaled address calculations and unrolls simple fixed countdown loops within a code budget. It can forward full words within a straight-line block and combine consecutive byte clears into aligned word stores. Use ordinary RAM for these operations. The two new memory passes are disabled when the input IR contains a volatile syscall. Misaligned clears fall back to bytes.

Run `bash experiments/jt/run.sh --jt-next` for the standalone checks. The [Doom, gzip and RTEMS results](../results/jt-next.md) also depend on specialized code generation for pinned inputs. The command-line flag alone does not reproduce those images.

### JT cost decisions

The [JT policy](../jt.py) compares relative instruction costs for indexed and advancing streams, conditional values, argument saves and mask updates. It removes duplicate zero materializations between stores. An ordinary eight-byte fill loop can use aligned word stores after proving the address sequence, unsigned backedge and availability of two scratch registers. The byte loop handles short inputs and the residual group. The compiler does not widen volatile word operations. The [benchmarks](../results/jt-cost.md) distinguish this policy from the opt-in gzip and Doom changes.

### JT memory loops and data placement

The [JT loop pass](../jt_data.py) runs after register allocation. A recognized 32-byte loop can switch from four ordered 8-byte copies to two 16-byte copies if both pointers are 16-byte aligned and four consecutive aligned local registers are available. An 8-byte overlap still takes the original path. A separate pattern replaces eight pairs of identical byte stores with halfword stores after runtime checks for adjacency and alignment. The loop retains both pointer updates. Unrecognized loops, tails and volatile word operations keep their original code.

For link-time data placement, [tools.data_order.solve](../tools/data_order.py) takes address-sorted tuples of start, length, alignment and symbol name plus a little-endian trace of 32-bit address and PC pairs. Bit 31 of the address marks a store. Inputs must identify movable, independent objects within a private region. The caller must enforce symbol ownership and the actual ABI alignment, then verify the linked addresses. Keep fixed memory, aliases, externally mapped buffers and ABI-defined layouts out of the region. The [Doom driver](../experiments/jt/data/banks.py) demonstrates this for a pinned set of zero-initialized objects. Pass `--experimental-data-placement` to the data study to compare that layout with the preferred Swift + JT image. General JT keeps its memory loop optimizations in either mode. [Measurements and reproduction](../results/jt-data.md)

### Automatic JT link order

Use [cache_order.py](../tools/cache_order.py) as an optional link step after compiling your objects. Supply the original GNU i960 `ld -r -Map` output and a trace of instruction line numbers from the same layout. Store each change of line as a little-endian unsigned 32-bit value, `(pc - text_base) >> 4`. Keep the original link directory for resolving object paths.

```sh
python3 tools/cache_order.py "$DOOM_BUILD/jtcost/cost.map" \
  "$DOOM_BUILD/jtauto/cost.lines" "$DOOM_BUILD/jtauto/choices.rsp" \
  --cwd "$DOOM_BUILD/six"
(cd "$DOOM_BUILD/six" && i960-elf-ld -r -Map ../jtauto/choices.map \
  -o ../jtauto/choices.o @../jtauto/choices.rsp)
```

A little-endian host and a C++17 compiler are required. The tool prints the predicted cache scores and writes a response file with one input per line. Use 3–4,096 unique i960 ELF32 objects with a single executable `.text` section each, aligned and sized in whole 16-byte lines. The first object stays at offset zero. The planner models ordinary alignment padding. Custom gaps, archives, paths containing whitespace and order-sensitive links are unsupported.

Moving objects can also move data or affect initialization and symbol resolution. Use reorderable inputs, check final addresses and validate the new program against an independent replay. See the [Doom measurements and runner](../results/jt-auto.md) for a complete example.

### Optional branch counts

Pass `--profile edges.json` with `--jt` to the IR or C driver or after the ELF output path. For example, the following counts favor the nonzero case of the checked-in frame checksum.

```json
{"frame_fnv":{"b0":{"b1":99,"b7":1}}}
```

Use `python3 ir960.py --jt --profile edges.json tests/kernels.ir frame_fnv:pi`. The numbers above are illustrative. Supply counts from the exact IR version being compiled. Map each named export to conditional blocks and each listed block to both successors with nonnegative integer counts. Omitted blocks retain their ordinary order unless relocated as a hot successor. A strictly hotter successor may move immediately after its source if still unplaced. The driver validates the graph shape, which cannot detect different code with the same block identifiers. Use independent evaluation inputs.

The [JT comparison](../results/jt.md) reports guest work and linked size. Some speed policies increase guest instructions. A physical cycle benefit has yet to be verified.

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
