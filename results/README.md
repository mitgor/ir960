# IR960 against patched GCC · 2026-12-27

[All studies](../docs/improvements.md#all-studies-in-order) · [Next · engine](engine.md) · [Raw data](study.json)

Replacing one Doom renderer function reduced whole-frame instruction counts by about **2%** with exact frame hashes. Substituting two page helpers in the separate RAM1 runner reduced the cost of the unchecked frame callback by **37.14%**. The two percentages cover different workloads and cannot be added.

All counts are executed i960 instructions in the functional interpreter. Card timing and FPS remain unmeasured. [Full study](study.json) · [Selected configuration](current.json) · [Initial baseline](../results.json)

## Unrolling

GCC 3.3.6 patched3 uses `-mrp -ffreestanding -O2`. The hot build adds `-funroll-loops`. The FTLC patch changes only eligible loops that would otherwise be unrolled twice. The adaptive policy selects eight iterations for unit countdown loops and four for other eligible loops. It meets both performance targets while keeping the seven-function span below hot GCC.

| Configuration | Span in bytes | Frame FNV | Stage + FNV | Column | Ready | Ring | Copy pages | Checked pages |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| GCC O2 | 528 | 388,620 | 518,156 | 1,807 | 3,602 | 2,304 | 65,648 | 295,024 |
| GCC hot | 1,344 | 242,891 | 323,851 | 1,362 | 3,602 | 2,304 | 50,224 | 282,768 |
| IR960 original | 880 | 242,893 | 388,621 | 1,510 | 2,866 | 1,024 | 49,248 | 278,672 |
| IR960 four | 1,136 | 242,893 | 323,853 | 1,360 | 2,866 | 1,024 | 41,056 | 270,480 |
| IR960 eight | 1,648 | 242,893 | 291,469 | 1,285 | 2,866 | 1,024 | 36,960 | 266,384 |
| **IR960 adaptive** | **1,296** | **242,893** | **291,469** | **1,285** | **2,866** | **1,024** | **41,056** | **270,480** |
| Adaptive with scheduling | 1,296 | 242,893 | 291,469 | 1,285 | 2,866 | 1,024 | 41,056 | 270,480 |

Each policy passed 540 differential cases plus 240 alignment and remainder cases per backend. The two page tests traced 4,096 accesses per backend, each a word load followed by its corresponding store. The adaptive stage loop at 64,767 bytes used 291,420 instructions in its main body, 56 in the tail and 12 elsewhere. The 199-pixel column used 1,224, 63 and 9 respectively.

The optional `--schedule` pass moves an independent index update between byte loads. Memory order is unchanged, so an aliased destination cannot overwrite a future input prematurely. Its assembly differs but instruction counts do not. Keep it optional until hardware measures load latency.

## ABI and real FIFO code

The probe starts in GCC, calls a bridge, then calls GCC and finally the FIFO helper. The control builds every function with GCC. The mixed image uses IR960 for the bridge and FIFO helper. All 288 nested calls per image matched Python references for zero to eight words. Totals were 12,864 for GCC and 12,736 for the mixed image. Both the bridge and helper change, so this comparison cannot isolate call overhead.

The stack fallback passed 66 further cases with 24 live values, a cyclic phi swap and loops with and without a nested call. The tests check saved registers, frame alignment and stack guards. Register-frame eviction to physical memory is outside the interpreter model.

The extracted slot expression from `rtems/accele160/doom_dma/key_fifo.h` matched 259 indices including wrap boundaries. The GCC wrapper with the expression inlined used 2,072 instructions, the wrapper calling GCC used 2,590, and the wrapper calling IR960 used 1,813. These are isolated invocation costs. The native FIFO test also passed 80,000 events, full refusal, guards, STOP and sequence checks. No RTEMS scheduler or interrupt code was replaced.

## Doom renderer

The input was the v20 patched-GCC platform object with pinned Freedoom 0.13.0. FTLC emitted a wrapper around `doom_column_c`, so the test compiled the actual internal definition in `game/doom/columns/column.c` using FTLC's original unroll settings. The first missing operations were signed extension, pointer loads and conditional selection for clamped indices. All 270 direct renderer cases passed.

The study weakens only the original symbol, links the IR960 definition and checks the final map and executed labels. The original code remains in the image. Executable sections grew from 373,104 to 373,920 bytes. Both inputs use the same WAD and key sequences. Hash comparisons include every frame. Means omit the first eight frames.

| Replay | Hash matches | GCC per frame | Mixed per frame | Change |
|---|---:|---:|---:|---:|
| Short walk | 168/168 | 852,089 | 834,101 | −2.11% |
| Seeded walk | 2,000/2,000 | 546,419 | 535,670 | −1.97% |

Loads and stores were identical on both walks. The measured difference applies to this v20 workload. Current SAV1 gameplay needs its own comparison.

## RAM1 staging

The original SAV1 runner uses GCC `-Os` and hoists FNV constants. The extracted GCC helper also uses `-Os`. Only the two inner page loops change in the IR960 variant. The same GCC code handles barriers, cache policy, sequence publication and ACK. The table counts a complete linked `_mark` call with immediate modeled host response.

| Sequence and response | Original GCC | Extracted GCC | IR960 helpers | vs original |
|---|---:|---:|---:|---:|
| 1, checked and ACK | 295,150 | 328,062 | 270,782 | −8.26% |
| 2, unchecked and ACK | 65,791 | 65,951 | 41,359 | −37.14% |
| 32, periodic check and ACK | 295,152 | 328,064 | 270,784 | −8.26% |
| 33, STOP at publication | 65,783 | 65,943 | 41,351 | −37.14% |

All three linked variants preserved the 16 odd pages, untouched gaps, chained checksum, publication sequence and expected exit. The host suite passed 18 tests. Four 90-frame runs using the mixed runner saved and restored a 15,537-byte slot across four pages, rejected corruption and recovered from a failed write.

## Reproduce the study

Run `./run.sh --study` from this repository after preparing the [standard benchmark dependencies](../docs/benchmarks.md#reproduce-on-the-apple-silicon-development-mac). This optional integration study also uses the following local inputs.

- `I960_ROOT` defaults to the sibling i960 checkout. The measured revision was `86bc7e6f`.
- `I960_WORK` supplies the v20 object in `var/v20-patched3-mac/plat` and `wad-pinned/freedoom1.wad`.
- `SAV1` defaults to the local study in `$I960_WORK/var/saves.0rUrjfBB`. It must contain the matching `runner-final` objects and `native-bal/doom-platform.o`. The original runner must match the pinned SAV1 package byte for byte.
- `DOOM2_WAD` selects the local Doom II asset for the existing save replay. The asset is not distributed with this repository. A native C compiler builds the FIFO test.

The study prints a fresh directory under `$I960_WORK/var`. It retains the full JSON, per-frame hashes, maps, ELF files, assembly, disassembly and rollback image. The recorded run used `var/ir960.dSgdAJz7` with compiler and harness revision `94303ea`. The standalone `./run.sh` reproduced [current.json](current.json) byte for byte.

## Card session

The offline packages in `runner/original`, `runner/gcc` and `runner/ir` each contain 466,944 bytes after padding. The original matches the pinned SAV1 package. All use the identical GCC engine blob. The separate renderer experiment is excluded from this pair.

1. With the HP online, confirm the live AcceleRAID 160 serial, 80960RS identity, native firmware, RAM1 readiness and recovery path against the i960 project. Verify both manifests, per-page checksums and the image hashes in [study.json](study.json). Keep the original package as rollback.
2. Alternate original and IR960 RAM-loaded runners in both orders. Use matched fresh sessions, the same recorded inputs, cache map, checksum interval, transport, frame ranges and logging. Exercise periodic checks, saves, STOP, drain and rearm. Stop on any mismatch, ownership fault or stall.
3. Record per-run duration, frames, checksum failures and card-produced FPS separately from browser delivery. Compare medians and spread across repeated pairs and include a sustained run. Retain the GCC default unless the improvement exceeds run-to-run variation with all audits passing.

No hardware qualification, firmware update or flash operation was performed.
