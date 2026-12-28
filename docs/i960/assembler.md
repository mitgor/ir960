# Reading and assembling IR960 output

[Documentation](../README.md) · [Architecture](architecture.md) · [Instruction index](instructions.md) · [Manuals](README.md)

IR960 writes the assembly dialect used by the project's GNU i960 ELF tools. Intel's [assembler guide][syntax] explains the language. Its `gas960` and `asm960` command lines describe historical tools. The commands below use the [project toolchain](../benchmarks.md) with binutils 2.27.

## Follow one function

From the repository root, run `python3 ir960.py tests/kernels.ir ring_space:iii`. The [C input](../../kernels.c) computes `(tail - head - 1) & mask`. Incoming g0 holds head, g1 holds tail and g2 holds mask.

```asm
.text
.align 4
.globl _ring_space
_ring_space:
Lring_space_b0:
subo g0,g1,g0
subo 1,g0,g0
and g2,g0,g0
ret
```

The two labels name the same address. The first is visible to the linker. The second identifies the entry block. In this dialect `.align 4` requests a boundary of 2⁴ bytes. [Assembler chapter 5][align] describes this exponent convention.

Read `subo a,b,d` as `d = b - a` modulo 2³². The first instruction consumes head before reusing g0 for the result. For head 3, tail 1 and mask 15, the low four bits after subtraction and decrement are 13. The AND returns 13 in g0.

## Operands and addressing

| Example | Meaning |
|---|---|
| `mov 7,r4` | Put a small literal in a local register. |
| `ldconst 4097,r4` | Ask the assembler to construct a constant. Check the expansion. |
| `lda 64(fp),sp` | Compute fp + 64 without dereferencing memory. |
| `ldob (g0),r4` | Read a byte at g0 and zero-extend it. Use ldib for sign extension. |
| `ldos 2(g0),r4` | Read an unsigned 16-bit value. The signed form is ldis. |
| `ld (g0)[g1*4],r4` | Read the word at g0 + 4 × g1. |
| `st r4,8(g0)[g1*4]` | Write r4 to g0 + 4 × g1 + 8. |
| `ldl (g0),r12` | Read a pair into r12 and r13. The scalar copy pattern requires 8-byte alignment. |
| `stq r4,(g1)` | Store r4 through r7. Reviewed fast paths check alignment before using wide transfers. |
| `callx _helper` | Call a symbol whose address the linker resolves. |

The allowed hardware index factors are 1, 2, 4, 8 and 16. The address uses a byte displacement. In a register group, use an even starting number for a pair and a multiple of four for a triple or quad. Check register alignment and memory alignment independently. See [Jx §2.3][addr] and [load semantics][load].

## Comparisons and branching

```asm
cmpo g0,g1
testl g0
ret
```

This returns 1 for an unsigned first argument less than the second. Use `cmpi` for signed words. In a combined instruction such as `cmpobne 0,r4,Lagain`, the target is taken if r4 is nonzero. A literal may require swapping the inputs and reversing the comparison. `cmpob` alone compares ordinal bytes, while `cmpobne` combines a word comparison and a branch. See [compare forms][cmp] and [branch forms][branch].

For `modify mask,src,dst`, the old destination supplies the bits outside the mask. Overwriting it prematurely breaks packed texture coordinates. For `emul`, the high word comes from an unsigned product. See the [fixed-point correction](../compiler.md#wide-values).

## Inspect the object

With `i960-elf-*` on PATH, run from IR960.

```sh
mkdir -p build
python3 ir960.py tests/kernels.ir ring_space:iii > build/ring.s
i960-elf-as -o build/ring.o build/ring.s
i960-elf-nm -n build/ring.o
i960-elf-objdump -dr build/ring.o
```

The verified ELF32 object has a global text symbol at offset zero. The bytes appear in memory order.

```text
00000000 <_ring_space>:
   0:  10 41 84 59  subo  g0,g1,g0
   4:  01 09 84 59  subo  1,g0,g0
   8:  92 00 84 58  and   g2,g0,g0
   c:  00 00 00 0a  ret
```

Use the relocation view to check symbol references before linking. Inspect the final ELF too. [Pseudo-instructions][pseudo], longer branch sequences, multiword addresses and alignment padding explain why source line count is a poor size estimate. [assemble.sh](../../assemble.sh) builds the GCC caller, assembles both compilers' output and links a harness at 0x100000. That address belongs to the interpreter test.

## Common problems

| Symptom | First check |
|---|---|
| Assembler rejects the first register | Confirm `i960-elf-as` is on PATH. Use pfp, sp, rip and fp for the special aliases. |
| Missing C symbol | Compare the leading underscore and global binding in both objects with nm. |
| Wrong sign or reversed bound | Check signed versus ordinal compare and the order of subtraction. |
| Unexpected branch count | Disassemble the linked address range. Short compare-and-branch forms have limited reach. |
| Failure only on an odd address | Review alignment guards and the narrower fallback before widening a load or store. |

[syntax]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/485276007-i960-assembler.pdf#page=121
[align]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/485276007-i960-assembler.pdf#page=71
[addr]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=43
[load]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=182
[cmp]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=145
[branch]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=147
[pseudo]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/485276007-i960-assembler.pdf#page=165
