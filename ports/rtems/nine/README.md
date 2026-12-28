# Optimizing the other nine RTEMS routines

[RTEMS port](../README.md) · [Previous benchmark](../ten/README.md) · [Measurements](results.json) · [Self-hosting experiment](../selfhost/README.md)

All nine routines executed fewer instructions than unrolled GCC in the RTEMS 4.6.6 software-clock test. This comparison excludes workspace clearing, the largest gain in the first experiment. The nine functions together used **15.0% fewer instructions and 15.4% fewer code bytes** than GCC 3.3.6 patched3 with `-O2 -funroll-loops`.

| Nine functions only | Executed instructions | Linked code bytes |
|---|---:|---:|
| GCC -O2 | 2,839 | 1,072 |
| GCC -O2 -funroll-loops | 2,382 | 1,248 |
| Previous IR960 at 4502753 | 2,590 | 1,216 |
| Tuned IR960 | 2,024 | 1,056 |

## Breakdown

Each result is instructions across all calls / bytes including linker alignment. Instructions in callees count toward their own function. The [late optimizations](tune.py) are specific to these [reviewed assembly inputs](inputs.json) and run after the [RTEMS lowering](../ten/lower.py). The regular backend is unchanged.

| Routine | Calls | Unrolled GCC | Previous IR960 | Tuned IR960 | Change |
|---|---:|---:|---:|---:|---|
| `_Thread_Handler_initialization` | 1 | 1,374 / 368 | 1,571 / 256 | 1,187 / 288 | Unroll two headers, pair aligned stores and keep a scalar fallback |
| `_Heap_Allocate` | 20 | 661 / 208 | 701 / 224 | 581 / 208 | Retain page size, reuse addresses and let the split case fall through |
| `_Thread_Set_priority` | 4 | 92 / 112 | 92 / 112 | 76 / 96 | Fold scaled addresses and use native complement |
| `_Workspace_Allocate_or_fatal_error` | 14 | 126 / 64 | 98 / 64 | 70 / 48 | Keep the return pointer in g0 |
| `_Thread_Start` | 3 | 48 / 80 | 45 / 80 | 42 / 80 | Forward g0 to the first callee |
| `_Thread_queue_Initialize` | 1 | 29 / 144 | 31 / 160 | 28 / 112 | Share the initial sentinel and zero register |
| `_Heap_Initialize` | 1 | 25 / 112 | 26 / 128 | 24 / 112 | Reuse the dummy flag and final pointer |
| `_Watchdog_Handler_initialization` | 1 | 18 / 96 | 20 / 128 | 11 / 64 | Store three words at each aligned chain, preserving padding |
| `_Objects_Handler_initialization` | 1 | 9 / 64 | 6 / 64 | 5 / 48 | Keep incoming arguments on the success path |

Thread initialization grew 32 bytes relative to the previous IR960 implementation. It saved 384 of the 566 instructions removed from the nine routines. The fast path depends on the header address. On the observed word-aligned, 16-byte-stride array, a base with bit 2 set gives an 8-byte-aligned pair at offset 4. A different allocation can take the scalar path.

## Complete software-clock run

| Platform flags | Substitutions | Instructions | Linked .text bytes | Payload bytes |
|---|---|---:|---:|---:|
| -O2 | GCC only | 144,450 | 23,168 | 58,308 |
| -O2 | Previous ten | 115,022 | 23,360 | 58,500 |
| -O2 | Tuned ten | 114,456 | 23,200 | 58,340 |
| -O2 -funroll-loops | GCC only | 79,657 | 25,936 | 61,076 |
| -O2 -funroll-loops | Previous ten | 62,971 | 25,872 | 61,012 |
| -O2 -funroll-loops | Tuned ten | 62,405 | 25,712 | 60,852 |

Here the ten substitutions include the unchanged IR960 workspace initializer at 3,606 instructions and 192 bytes. Against the previous matched IR960 image, the complete unrolled run saved 0.9% of instructions and 160 bytes. Including the earlier workspace optimization, it saved 21.7% of instructions and 224 bytes versus unrolled GCC. Plain -O2 still produces a 32-byte smaller kernel than the paired IR960 build.

The original -Os profile with the additional IR960 chain initializer also passed. Its eleven-function image used 114,743 instructions and 23,008 text bytes. The compiler bootstrap uses that archive in a separate test.

## Verification and reproduction

Complete the [offline ten-function build](../ten/README.md#reproduce-offline) first. Keep its output directory in `out` and run from the IR960 root.

```sh
ports/rtems/nine/run.sh "$out"
ports/rtems/selfhost/run.sh "$out"
```

The [runner](run.sh) uses the existing RTEMS IR, controls and private instruction-tracing emulator. It rebuilds the tuned objects, runs [941 direct comparisons](../ten/direct.py) with GCC, unrolled GCC and previous IR960, and [remeasures](record.py) the images. These checks cover full memory regions, padding, call arguments, preserved registers, fatal paths, both header alignments and repeated allocations. The board test requires the same entry counts, tick-five wake, ten software ticks, successful return and final park address. The counts cover kernel RAM entry through return and exclude the reset copy. They measure this emulator workload only. No hardware timing or steady-state scheduler performance is implied.
