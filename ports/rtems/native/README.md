# IR960 running on i960 under RTEMS

[RTEMS port](../README.md) · [Offline build instructions](../ten/README.md#reproduce-offline) · [Emulator results](results.json)

An RTEMS 4.6.6 worker on the emulated 80960RS compiles trusted FTLC text IR directly to i960 machine code in RAM. The worker then calls that code. This is a freestanding port of IR960's [stack lowering](../../../spill.py) for scalar functions. The C frontend, full IR validator and optimizing register allocator still run on the host. Self-compilation currently covers two instruction encoders.

## What runs where

1. On the host, IR960 builds the initial [register and memory encoders](encode.c). GCC 3.3.6 cross-compiles the [parser and emitter](native.c) and [worker test](selftest.c). The [bundler](bundle.py) checks the source IR with IR960's validator and embeds the text of the two encoders and seven [test exports](../../../tests/kernels.ir).
2. On RTEMS, the worker compiles the encoders again from text. It checks them against the bootstrap versions and uses the newly generated functions for all subsequent encoding. The emitter handles stack slots, simultaneous phi copies and forward and backward branch fixups.
3. The worker compiles and executes ring space, ready index, frame hash, staging, column, page copy and checked page copy. It checks the results before sleeping for five software ticks.
4. The [verifier](verify.py) checks the report in the stock emulator and repeats the run with instruction tracing. It requires nine compiler entries and execution at nine distinct generated entry points. The compiled register encoder ran 178 times and the memory encoder ran 830 times.

| Measured quantity | Result |
|---|---:|
| Compiler and initial encoder object text | 4,608 bytes |
| Compiler static BSS | 12,016 bytes |
| Generated machine code excluding alignment | 5,868 bytes |
| Test code arena capacity | 16,384 bytes |
| Full RTEMS test image including IR and buffers | 110,772 bytes |
| Instructions executed in generated code | 218,432 |
| Passed result checks | 146 |

## Calling the backend

Include [native.h](native.h) and link the compiler and encoder objects. Pass one NUL-terminated export as validated by [bundle.py](bundle.py). Supply a separate word-aligned output array and its capacity in words. Pass a null final argument to use the linked encoders. On success `ir960_compile` returns the number of words emitted. On failure it returns zero and the caller must discard the output.

The compiler has static scratch storage and requires serialized calls. Limits are eight argument words, 16 blocks numbered 0–15, 160 operations, SSA IDs 0–159 and four incoming edges per phi. The supported instructions are listed in [native.c](native.c). Only low-word values and addresses are supported. Generated functions reserve 1,280 bytes above the register frame. External calls, floating point, general 64-bit arithmetic and ELF generation are outside this port.

Use reviewed inputs only. The compiler does not isolate generated code or validate arbitrary memory accesses. The emulator test uses fresh RAM for each function and leaves interrupts masked. Real hardware still needs executable-memory and cache-coherence validation. No board was programmed.
