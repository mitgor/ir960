# The i960 architecture behind IR960

[Documentation](../README.md) · [Assembler](assembler.md) · [Instruction index](instructions.md) · [Manuals](README.md)

## Target and scope

IR960 first targets the **80960RS** on the Mylex AcceleRAID 160. It integrates an **80960JT** core. The Jx programming model explains instructions. The RS datasheet defines the integrated part. Intel also points to the RM/RN manual for system programming. The older DAC960PG has a different RP processor. See the [board identification evidence][identity] before using any device register description.

The benchmark uses a little-endian 32-bit address space. A byte is 8 bits, a short 16, a word 32, a long operand 64, a triple 96 and a quad 128. These are instruction operand names. A C `long` in the ILP32 workload is 32 bits. FTLC's optimizer can represent pointers with 64-bit IR values even when the target address is 32 bits. The [ABI signature](../compiler.md#signatures) determines which values represent addresses.

## Register map

| Assembler name | Role | What to check in IR960 |
|---|---|---|
| `pfp` (r0) | Previous frame pointer and return information | Low bits carry control information. Treating the raw word as a plain address is unsafe. |
| `sp` (r1) | Stack pointer | The stack grows toward higher addresses. |
| `rip` (r2) | Return instruction pointer | Ordinary calls and returns manage it. |
| `r3`–`r15` | Locals in the current register set | The scalar allocator starts at r4. Values live across calls can stay here. |
| `g0`–`g7` | Shared argument and scratch registers | The scalar ABI returns one word in g0. A callee can overwrite these registers. |
| `g8`–`g12` | Preserved by the standard C convention | g12 can hold a position-independent data base. The scalar pool excludes these registers. |
| `g13` | Scratch, also used for some aggregate results | Private optimized paths need their own liveness checks. |
| `g14` | Argument block or leaf link | Ordinary small calls expect zero. A leaf linkage convention needs explicit agreement. |
| `fp` (g15) | Current frame base | The first 64 bytes are reserved for the local register set. |
| `ip`, `ac`, `pc`, `tc` | Instruction pointer and arithmetic, process and trace controls | Here pc denotes process controls. |

These conventions combine hardware roles with the C ABI. See [Jx §3.2][registers], [assembler table 7-7][aliases] and [compiler §7, pp. 7-15 onward][abi]. The [allocator](../../ir960.py) deliberately uses a subset.

## Calls, frames and spills

A normal `call` or `callx` gives the callee a new local register set. Globals remain shared. An ordinary `ret` restores the calling context. A `bal` or `balx` preserves a link without performing the same frame transition. Replacing a call with a branch changes the contract for returns and live locals.

For example, [spill.py](../../spill.py) places the first spilled SSA value at `64(fp)`, then advances four bytes per value. Space for parallel copies follows the values. The extra size rounds up to 64 bytes and cannot exceed 4,032 bytes. It reserves this space by increasing sp and restores sp to `64(fp)` before return.

This software spill is separate from the processor spilling cached local register sets when calls nest. The RS datasheet describes seven cached sets. The interpreter saves frames in a host list. Timing deep calls there cannot measure physical spill traffic. See [Jx chapter 7][calls] and [RS §2.2.6][local].

## Conditions and arithmetic

Ordinals use unsigned interpretation. Integer operations can have different signed overflow behavior. For wraparound arithmetic the backend emits `addo`, `subo` and `mulo`. A compare puts the relation of **first source to second source** in the low three bits of ac. See [Jx §3.7.2.2][cc].

| Relation | Bits | Suffix |
|---|---|---|
| Less | 100 | l |
| Equal | 010 | e |
| Greater | 001 | g |
| Unordered | 000 | no |

For ordered comparisons, le, ge and ne combine the appropriate bits. A branch consumes the previous condition. A `test` produces a 0 or 1. A conditional select chooses the second source when true. Check all intervening instructions for condition changes, including combined compares and branches.

## Instructions and memory

| Encoding | Typical use | Code-size implication |
|---|---|---|
| REG | Register arithmetic, bit operations, small literals | One word. A literal field can hold 0 through 31 where allowed. |
| CTRL | Direct branch, call or return | One word. The branch displacement is relative to the instruction. |
| COBR | Compare and branch, bit branches and tests | One word with a shorter reach for branches. Inspect expansions. |
| MEMA | Absolute or base plus small unsigned offset | One word for an offset through 4,095. |
| MEMB | Indexed, indirect and full displacement forms | A displacement can add a second word. |

An extra displacement word increases fetch footprint without adding a retired operation. A single multiword load can touch several data words. Compare the instruction count, linked size and cache events separately. See [Jx §2.3][address], [§5.1][forms] and [appendix C][bits].

## Caches and device memory

The [80960RS datasheet][rs] specifies 16 KiB of instruction cache, 4 KiB of data cache and 1 KiB of on-chip data RAM. In the [functional model](../../i960fast.py) the instruction cache is two-way and the data cache is direct mapped. Both use 16-byte lines. Two addresses 4 KiB apart share a data-cache index. The default word-valid policy can count several misses on one line. The study counts write misses without allocating on a store.

The model does not resolve actual bus delays, external-master coherency, interrupts or physical register-window costs. A volatile load or store preserves an access in the compiler. Shared buffers still need a platform-specific ownership and visibility protocol. Consult [RM/RN chapter 4][cache] for cache behavior and the [benchmark limits](../benchmarks.md) before applying performance results.

[identity]: https://github.com/mitgor/i960-rtems/blob/1b5617c57d8508073d1017426043f6e8870f1d66/docs/hardware/PROCESSOR-IDENTITY.md
[registers]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=49
[aliases]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/485276007-i960-assembler.pdf#page=132
[abi]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/65123004-compiler-users-manual.pdf#page=215
[calls]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=236
[local]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/27332806-80960rs-datasheet.pdf#page=13
[cc]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=67
[address]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=42
[forms]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=87
[bits]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=517
[rs]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/27332806-80960rs-datasheet.pdf#page=12
[cache]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/27315801-rm-rn-developers-manual.pdf#page=79
