# IR960 for i960 and RTEMS

[Project home](../../README.md) · [Compiler ABI](../../docs/compiler.md) · [Architecture](../../docs/i960/architecture.md) · [Verification data](verified.json)

This optional port uses the [standalone object driver](../../tools/ir960-cc) for a mixed build of the [AcceleRAID 160 bounded profile](https://github.com/mitgor/i960-rtems/tree/1b5617c57d8508073d1017426043f6e8870f1d66/rtems/accele160). The target is the Intel 80960RS with the project's little-endian i960 ABI. GCC's `-mrp` selects its code-generation model.

The [latest nine optimizations](nine/README.md) reduced the complete software-clock test to 62,405 instructions, compared with 79,657 for unrolled GCC and 62,971 in the [previous benchmark](ten/README.md). The [self-hosting C subset](selfhost/README.md) rebuilds its compiler inside RTEMS. The [native FTLC IR backend](native/README.md) remains available separately. Hardware execution and interrupt-driven preemption remain untested.

The [gzip benchmark](gzip/README.md) compares four GCC settings, optimizing IR960 and the self-hosted C subset on identical compression and decompression workloads.

The original single-function build below provides the starting point for these experiments. IR960 compiles `_Chain_Initialize` from RTEMS 4.6.6. GCC 3.3.6 patched3 builds the rest of the Classic kernel, the task application, startup, context switching and remaining chain routines.

## Compile one object

[Build the exporter](../../README.md#compile-c) first. With `i960-elf-as` on PATH, run from the IR960 root.

```sh
tools/ir960-cc -o build/ring.o kernels.c ring_space:iii
i960-elf-nm build/ring.o
```

The [driver](../../tools/ir960-cc) accepts an output ending in `.o`, a freestanding C file and one or more explicit signatures. The result exports `_ring_space` with the project's leading underscore. Link the object with the existing RTEMS application using its own linker script. The driver uses the [scalar subset](../../docs/compiler.md#signatures). It does not import RTEMS headers or supply a system runtime. Isolate helpers with the target preprocessor when using RTEMS types.

| Setting | Purpose |
|---|---|
| `I960_AS` | Path to a native i960 ELF assembler |
| `I960_TC` | Absolute directory containing `patched3/bin`. When set, run that assembler inside the project's amd64 Docker image instead. |
| `IR960_NATIVE=1` | Use a Linux-native IR exporter built with `tools/build-frontend.sh --native` |
| `IR960_SAVE_IR` | New path for the intermediate representation |

## Reproduce the RTEMS check

Use an [i960-rtems checkout](https://github.com/mitgor/i960-rtems) and the [cross-toolchain workspace](../../docs/benchmarks.md#reproduce-on-the-apple-silicon-development-mac). This check needs the local image `i960-repro-toolchain:22.04`, the exporter and the board emulator. The target sources and patched newlib inputs come from `artifacts/rtems-20261011/sources` in the platform checkout. The build verifies those archives against the project's manifest. No WAD, live card or host PCI connection is required.

```sh
export I960_ROOT="$(cd ../i960 && pwd)"
export I960_WORK="$HOME/Documents/i960-doom-repro-20261129"
sh "$I960_ROOT/rtems/accele160/emulator/build.sh"
./ports/rtems/run.sh
```

The [runner](run.sh) uses a fresh directory under `build/rtems`. It mounts the platform sources and toolchain read-only and disables container networking. Inspect `verified.json`, `mixed.map`, `chain.ir`, `mixed.dis` and the emulator logs there. The GCC control is under `accele160/`. All generated kernels and extracted source stay local.

1. Rebuild the GCC profile with its own headers and linker script. Preprocess the original chain translation unit with the same target flags.
2. [Separate the reviewed initializer](extract.py), type declarations and three inline helpers. Verify their digest. Its ABI is `_Chain_Initialize:ppii` for header, storage, count and stride. The function returns void.
3. [Link](link.sh) the IR960 object with a copy of the RTEMS archive. The replacement GCC member omits only that function body. The other routines keep their interrupt masking code.
4. [Test](check.py) each initializer in the IR960 interpreter. Compare pointers, overlapping sentinel nodes, padding, guard bytes and preserved registers. Check the link map and symbol address.
5. The [synthetic reset stub](boot.S) copies the kernel into emulator RAM and calls the board profile. A separate diagnostic copy places a self-branch at the initializer address to prove that execution reaches it. Run the unchanged image separately and verify the return, nonce, task result, wake tick, loop counter, BSS boundary and final park address.

## Recorded result

| Check | GCC | Mixed IR960 and GCC |
|---|---:|---:|
| Direct cases passed | 240 | 240 |
| Linked payload bytes | 58,004 | 58,116 |
| Worker wake tick | 5 | 5 |
| Software ticks delivered | 10 | 10 |
| Return code | 0 | 0 |

The mixed payload grew by 112 bytes. This is a correctness test. The synthetic reset and software clock do not establish production boot behavior or physical timing. The branch does not modify any card, flash image or production build.

## Next steps

- Measure steady-state allocation and task switches across several ready-chain alignments.
- Expand the native backend's validated instruction set and test code publication on real hardware before deployment.
