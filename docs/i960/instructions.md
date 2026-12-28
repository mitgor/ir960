# Jx instruction index

[Documentation](../README.md) · [Architecture](architecture.md) · [Assembler](assembler.md) · [Manuals](README.md)

Search this page for a mnemonic. The 69 groups follow Intel 272483-002 §6.2. The links use PDF page numbers. If your browser downloads the PDF, go to the page in the last column. The notes explain what to check when reading a listing. This index covers the core beyond the operations accepted by [IR960](../compiler.md) or implemented by the [interpreter](../../i960fast.py).

For binary fields see [appendix B][op] and [appendix C][enc]. For assembler expansions such as `ldconst`, see [pseudo-instructions](assembler.md#inspect-the-object).

| Section | Mnemonics | Reading notes | PDF page |
|---|---|---|---:|
| 6.2.1 | `addono` `addog` `addoe` `addoge` `addol` `addone` `addole` `addoo` `addino` `addig` `addie` `addige` `addil` `addine` `addile` `addio` | Conditional addition. Check the fallback value when the condition fails. | [119][p119] |
| 6.2.2 | `addc` | Addition with input carry and condition-code output. | [122][p122] |
| 6.2.3 | `addo` `addi` | Use addo for low-word addition without signed overflow traps. | [123][p123] |
| 6.2.4 | `alterbit` | Change one bit based on the condition code. | [124][p124] |
| 6.2.5 | `and` `andnot` | andnot clears the second operand’s bits selected by the first. | [125][p125] |
| 6.2.6 | `atadd` | Atomic read and add. Outside the IR960 volatile contract. | [126][p126] |
| 6.2.7 | `atmod` | Atomic masked update. Requires separate memory semantics. | [127][p127] |
| 6.2.8 | `b` `bx` | Relative or effective-address jump with no fresh register frame. | [128][p128] |
| 6.2.9 | `bal` `balx` | Branch and keep a link. Check the return convention before rewriting calls. | [129][p129] |
| 6.2.10 | `bbc` `bbs` | Test the selected bit and jump on zero or one. | [131][p131] |
| 6.2.11 | `be` `bne` `bl` `ble` `bg` `bge` `bo` `bno` | Branch on the condition code left by an earlier instruction. | [133][p133] |
| 6.2.12 | `bswap` | Reverse byte order within a word. | [135][p135] |
| 6.2.13 | `call` | Call using a displacement and a new local register set. | [136][p136] |
| 6.2.14 | `calls` | Dispatch through the system procedure table. | [137][p137] |
| 6.2.15 | `callx` | Call via an effective address. IR960 uses this for external symbols. | [139][p139] |
| 6.2.16 | `chkbit` | Set the condition from a bit test. | [141][p141] |
| 6.2.17 | `clrbit` | Clear the selected bit. | [142][p142] |
| 6.2.18 | `cmpdeci` `cmpdeco` | Compare and decrement. Check both the comparison and the new counter. | [143][p143] |
| 6.2.19 | `cmpinci` `cmpinco` | Compare and increment. The comparison uses the original operands. | [144][p144] |
| 6.2.20 | `cmpi` `cmpib` `cmpis` `cmpo` `cmpob` `cmpos` | Compare first source against second. Width and signedness matter. | [145][p145] |
| 6.2.21 | `cmpibe` `cmpibne` `cmpibl` `cmpible` `cmpibg` `cmpibge` `cmpibo` `cmpibno` `cmpobe` `cmpobne` `cmpobl` `cmpoble` `cmpobg` `cmpobge` | Compare and branch in one instruction when the target fits. | [147][p147] |
| 6.2.22 | `concmpi` `concmpo` | Conditional comparison for chained predicates. | [150][p150] |
| 6.2.23 | `dcctl` | Data-cache operations are processor-specific. | [152][p152] |
| 6.2.24 | `divi` `divo` | Divide the second input by the first. Check zero and signed overflow. | [159][p159] |
| 6.2.25 | `ediv` | Divide a double-word ordinal and retain the remainder. | [160][p160] |
| 6.2.26 | `emul` | Multiply ordinals into an even register pair. Correct the high word for signed inputs. | [161][p161] |
| 6.2.27 | `eshro` | Shift across a pair of source registers. | [162][p162] |
| 6.2.28 | `extract` | Extract a field by position and length. | [163][p163] |
| 6.2.29 | `faulte` `faultne` `faultl` `faultle` `faultg` `faultge` `faulto` `faultno` | Raise a fault on the specified condition. | [164][p164] |
| 6.2.30 | `flushreg` | Materialize cached register frames in memory. | [166][p166] |
| 6.2.31 | `fmark` | Force a trace mark event. | [167][p167] |
| 6.2.32 | `halt` | Stop execution under processor control. | [168][p168] |
| 6.2.33 | `icctl` | Instruction-cache operations require the correct core and execution mode. | [170][p170] |
| 6.2.34 | `intctl` | Control global interrupt state. | [178][p178] |
| 6.2.35 | `intdis` | Disable interrupts. | [180][p180] |
| 6.2.36 | `inten` | Enable interrupts. | [181][p181] |
| 6.2.37 | `ld` `ldob` `ldos` `ldib` `ldis` `ldl` `ldt` `ldq` | Read memory. Signed byte and short forms extend the sign bit. | [182][p182] |
| 6.2.38 | `lda` | Compute an effective address without reading the data there. | [185][p185] |
| 6.2.39 | `mark` | Mark a trace point. | [186][p186] |
| 6.2.40 | `modac` | Masked update to arithmetic controls. | [187][p187] |
| 6.2.41 | `modi` | Signed modulo. Check the sign rule before substituting for C remainder. | [188][p188] |
| 6.2.42 | `modify` | Merge selected source bits into a live destination. | [189][p189] |
| 6.2.43 | `modpc` | Access process controls with a mask. | [190][p190] |
| 6.2.44 | `modtc` | Access trace controls with a mask. | [192][p192] |
| 6.2.45 | `mov` `movl` `movt` `movq` | Copy one to four registers. Respect register group boundaries. | [193][p193] |
| 6.2.46 | `muli` `mulo` | Keep the low product word. The signed form can report overflow. | [196][p196] |
| 6.2.47 | `nand` | Complement the AND result. | [197][p197] |
| 6.2.48 | `nor` | Complement the OR result. | [198][p198] |
| 6.2.49 | `not` `notand` | Unary inversion or AND with a complemented input. | [199][p199] |
| 6.2.50 | `notbit` | Toggle a selected bit. | [200][p200] |
| 6.2.51 | `notor` | Combine a complemented input and the other input with OR. | [201][p201] |
| 6.2.52 | `or` `ornot` | OR or OR with the first source complemented. | [202][p202] |
| 6.2.53 | `remi` `remo` | Remainder after division. Keep the signed and ordinal cases separate. | [203][p203] |
| 6.2.54 | `ret` | Return according to the active frame type. | [204][p204] |
| 6.2.55 | `rotate` | Rotate the source left within a word. | [206][p206] |
| 6.2.56 | `scanbit` | Search from the high end for a set bit. Handle the empty mask. | [207][p207] |
| 6.2.57 | `scanbyte` | Check for equal bytes in corresponding positions. | [208][p208] |
| 6.2.58 | `selno` `selg` `sele` `selge` `sell` `selne` `selle` `selo` | Select source two on true and source one on false. | [209][p209] |
| 6.2.59 | `setbit` | Set the selected bit. | [211][p211] |
| 6.2.60 | `shlo` `shro` `shli` `shri` `shrdi` | Shift by the first operand. Arithmetic right shift and dividing shift round differently. | [212][p212] |
| 6.2.61 | `spanbit` | Search from the high end for a clear bit. | [215][p215] |
| 6.2.62 | `st` `stob` `stos` `stib` `stis` `stl` `stt` `stq` | Write memory. Check alignment and access width before widening. | [216][p216] |
| 6.2.63 | `subc` | Subtract with carry for multiword arithmetic. | [220][p220] |
| 6.2.64 | `subono` `subog` `suboe` `suboge` `subol` `subone` `subole` `suboo` `subino` `subig` `subie` `subige` `subil` `subine` `subile` `subio` | Conditional subtraction. Preserve the operand order. | [221][p221] |
| 6.2.65 | `subi` `subo` | Subtract the first operand from the second. IR960 uses subo for wraparound. | [224][p224] |
| 6.2.66 | `syncf` | Synchronize fault reporting. | [225][p225] |
| 6.2.67 | `sysctl` | Processor system control. Consult the specific part manual. | [226][p226] |
| 6.2.68 | `teste` `testne` `testl` `testle` `testg` `testge` `testo` `testno` | Materialize a condition as a word containing zero or one. | [230][p230] |
| 6.2.69 | `xnor` `xor` | Bitwise equivalence or exclusive OR. | [232][p232] |

[op]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=505
[enc]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=517
[p119]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=119
[p122]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=122
[p123]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=123
[p124]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=124
[p125]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=125
[p126]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=126
[p127]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=127
[p128]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=128
[p129]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=129
[p131]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=131
[p133]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=133
[p135]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=135
[p136]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=136
[p137]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=137
[p139]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=139
[p141]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=141
[p142]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=142
[p143]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=143
[p144]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=144
[p145]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=145
[p147]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=147
[p150]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=150
[p152]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=152
[p159]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=159
[p160]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=160
[p161]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=161
[p162]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=162
[p163]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=163
[p164]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=164
[p166]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=166
[p167]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=167
[p168]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=168
[p170]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=170
[p178]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=178
[p180]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=180
[p181]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=181
[p182]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=182
[p185]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=185
[p186]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=186
[p187]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=187
[p188]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=188
[p189]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=189
[p190]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=190
[p192]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=192
[p193]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=193
[p196]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=196
[p197]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=197
[p198]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=198
[p199]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=199
[p200]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=200
[p201]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=201
[p202]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=202
[p203]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=203
[p204]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=204
[p206]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=206
[p207]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=207
[p208]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=208
[p209]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=209
[p211]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=211
[p212]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=212
[p215]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=215
[p216]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=216
[p220]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=220
[p221]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=221
[p224]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=224
[p225]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=225
[p226]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=226
[p230]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=230
[p232]: https://raw.githubusercontent.com/mitgor/i960-rtems/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf#page=232
