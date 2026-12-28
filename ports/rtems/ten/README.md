# Ten more RTEMS 4.6.6 kernel functions

[RTEMS port](../README.md) · [Raw measurements](results.json) · [Run the compiler on RTEMS](../native/README.md)

The ten IR960 functions used **6,196 instructions and 1,408 bytes** during the bounded AcceleRAID 160 software-clock test. GCC 3.3.6 patched3 with `-O2 -funroll-loops` used 22,882 instructions and 1,472 bytes. Replacing just these ten functions saved **16,686 instructions and 64 bytes**. The worker woke on tick 5, completed ten software ticks and returned success in every image.

## Matched kernel builds

Each pair uses identical application, startup, context and library objects. The GCC controls rebuild the whole profile with the specified flags. The paired IR960 image replaces nine archive members containing the ten functions. The chain initializer stays with GCC for these pairs.

| Kernel build | Ten instructions | Ten bytes | Whole run instructions | Linked .text bytes | Payload bytes |
|---|---:|---:|---:|---:|---:|
| GCC -O2 | 35,624 | 1,216 | 144,450 | 23,168 | 58,308 |
| GCC -O2 plus ten IR960 functions | 6,196 | 1,408 | 115,022 | 23,360 | 58,500 |
| GCC -O2 -funroll-loops | 22,882 | 1,472 | 79,657 | 25,936 | 61,076 |
| GCC -O2 -funroll-loops plus ten IR960 functions | 6,196 | 1,408 | 62,971 | 25,872 | 61,012 |

Against unrolled GCC the ten functions used 72.9% fewer instructions and 4.3% less code. The entire run used 20.9% fewer instructions. Against plain -O2, IR960 saved 82.6% of the ten functions' instructions at a cost of 192 bytes.

## Function breakdown

Each entry reports total instructions across all calls and linked code bytes, including alignment. The ten routines were selected from executed, nonprivileged code that could be isolated from assembly. Interrupt masking and context switching remain platform code.

| Function | Calls | GCC -O2 insn / bytes | Unrolled GCC insn / bytes | IR960 insn / bytes |
|---|---:|---:|---:|---:|
| `_Workspace_Handler_initialization` | 1 | 32,785 / 144 | 20,500 / 224 | 3,606 / 192 |
| `_Thread_Handler_initialization` | 1 | 1,821 / 224 | 1,374 / 368 | 1,571 / 256 |
| `_Heap_Allocate` | 20 | 661 / 208 | 661 / 208 | 701 / 224 |
| `_Workspace_Allocate_or_fatal_error` | 14 | 126 / 64 | 126 / 64 | 98 / 64 |
| `_Thread_Set_priority` | 4 | 92 / 112 | 92 / 112 | 92 / 112 |
| `_Thread_Start` | 3 | 48 / 80 | 48 / 80 | 45 / 80 |
| `_Thread_queue_Initialize` | 1 | 39 / 112 | 29 / 144 | 31 / 160 |
| `_Heap_Initialize` | 1 | 25 / 112 | 25 / 112 | 26 / 128 |
| `_Watchdog_Handler_initialization` | 1 | 18 / 96 | 18 / 96 | 20 / 128 |
| `_Objects_Handler_initialization` | 1 | 9 / 64 | 9 / 64 | 6 / 64 |

Workspace clearing accounts for the gain. The other nine used 2,590 instructions versus 2,382 for unrolled GCC. Thread initialization accounts for 197 of the 208 extra instructions. This boot workload cannot predict steady-state scheduling throughput or hardware cycles.

## Prior branch comparison

These images retain the earlier IR960 `_Chain_Initialize` and the original GCC -Os platform code. The last row runs eleven IR960 functions together. Startup clears BSS byte by byte, so compare within this table when assessing the original platform build.

| Ten-function setting | Whole run instructions | Linked .text bytes | Payload bytes |
|---|---:|---:|---:|
| Prior GCC -Os | 144,756 | 22,976 | 58,116 |
| GCC -O2 | 144,737 | 22,976 | 58,116 |
| GCC -O2 -funroll-loops | 131,995 | 23,232 | 58,372 |
| IR960 | 115,309 | 23,168 | 58,308 |

## Method and scope

- [Preprocess](pre.sh) the original score sources with the target GCC headers. [Adapt the FTLC input](prepare.py) by declaring unused assembly helpers and spelling out two ILP32 constants. A separate [frontend patch](layout.patch) aligns ordinary C records like the target GCC for these units. The ready chain stride is 16 bytes and Thread_Control is 368 bytes. This is a tested subset of the target layout rules.
- [Lower](lower.py) only the [reviewed functions](reviewed.json). The port adds unsigned remainder and normalizes complement and volatile writes. Two [assembly specializations](loops.py) require exact matching input hashes. They clear aligned workspace in four quadword stores per iteration with a word fallback and advance through the ready chains without touching padding. The default exporter and general IR960 backend are unchanged.
- [Exercise](direct.py) the same object files at common test addresses in the fast i960 interpreter. The 761 comparisons cover return values, external call arguments, fatal paths, memory and preserved registers. [Link](link.sh) the mixed images and [rebuild both controls](controls.sh).
- [Trace](trace.py) a private copy of the strict board emulator. [Count](record.py) one dispatched instruction per IP from RAM entry through return, excluding reset copy and park. Assign instructions to the linked function ranges, excluding callees. Use symbol and linker map boundaries for static size. A two-word instruction counts once. The payload includes BSS space. The native compiler test runs separately.

## Reproduce offline

Use the [platform checkout, toolchain and local images](../README.md#reproduce-the-rtems-check) plus the pinned FTLC checkout and its cached Linux bootstrap. Run from the IR960 root. The following example uses the local reproduction workspace.

```sh
export I960_ROOT="$(cd ../i960 && pwd)"
export I960_WORK="$HOME/Documents/i960-doom-repro-20261129"
export FTLC_SOURCE="$I960_WORK/src/ftlc" IR960_OFFLINE=1
sh "$I960_ROOT/rtems/accele160/emulator/build.sh"
tools/build-frontend.sh
IR960_RTEMS=1 tools/build-frontend.sh
ports/rtems/run.sh > build/rtems-base.log
out=$(head -1 build/rtems-base.log | cut -d' ' -f3-)
ports/rtems/ten/run.sh "$out"
ports/rtems/native/run.sh "$out"
```

Each base run creates a fresh directory. Use it once for the ten-function build. Both follow-up scripts compare generated receipts with the checked-in JSON. Inspect `$out/ten` for preprocessed files, assembly, maps, traces and ELF files. No platform sources or binaries are included here.
