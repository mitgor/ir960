# Intel i960 manual library

[Source inventory and mirrors](https://github.com/mitgor/i960-rtems/blob/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/README.md)

Start with the 80960RS datasheet for the target, the Jx manual for instructions and the assembler guide for syntax. The 273164 update cover lists RM/RN. Verify individual errata against the RS stepping.

[Documentation](../README.md) · [Architecture](architecture.md) · [Optimization priorities](optimization.md) · [Assembler](assembler.md) · [Instructions](instructions.md)

Use [the converter](../../tools/manuals.py) with Poppler and a local i960 checkout to generate searchable page-by-page Markdown in the ignored build directory. Run from IR960.

```sh
python3 tools/manuals.py ../i960/docs/reference/intel-i960
```

Open `build/manuals/README.md`. The [manifest](manuals.json) pins each PDF by checksum and page count. Use the linked originals for diagrams and typography. Text extraction can lose symbols, subscripts and table alignment.

| Intel publication | Guide | Pages | What to look up |
|---|---|---:|---|
| 272483002 | [Jx developer’s manual](https://github.com/mitgor/i960-rtems/blob/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272483002-jx-developers-manual.pdf) | 578 | Data formats, addressing, calls, instruction semantics and encodings |
| 272852006 | [Jx specification update](https://github.com/mitgor/i960-rtems/blob/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/272852006-jx-spec-update.pdf) | 28 | Check core errata against the part and stepping |
| 27315801 | [RM/RN developer’s manual](https://github.com/mitgor/i960-rtems/blob/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/27315801-rm-rn-developers-manual.pdf) | 876 | Integrated core, memory controller, cache policy, PCI and DMA |
| 27316003 | [IQ80960RM evaluation board](https://github.com/mitgor/i960-rtems/blob/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/27316003-iq80960rm-board.pdf) | 86 | Board-specific examples for RM |
| 27316403 | [RM/RN specification update](https://github.com/mitgor/i960-rtems/blob/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/27316403-rm-rn-rs-spec-update.pdf) | 22 | Errata and clarifications. Confirm applicability to RS |
| 27316601 | [RM/RN initialization](https://github.com/mitgor/i960-rtems/blob/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/27316601-rm-rn-initialization.pdf) | 32 | Reset and boot background |
| 273176001 | [JA/JF/JD to JT migration](https://github.com/mitgor/i960-rtems/blob/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/273176001-ja-jf-jd-to-jt.pdf) | 10 | Differences between the Jx variants |
| 27332806 | [80960RS datasheet](https://github.com/mitgor/i960-rtems/blob/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/27332806-80960rs-datasheet.pdf) | 52 | Identify the target and its cache sizes first |
| 273396001 | [RM/RN to 80303 migration](https://github.com/mitgor/i960-rtems/blob/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/273396001-rm-rn-to-80303.pdf) | 10 | Differences between related I/O processors |
| 48527706 | [i960 software utilities](https://github.com/mitgor/i960-rtems/blob/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/48527706-i960-utilities.pdf) | 390 | Object formats, archives, linking and inspection |
| 65123004 | [i960 compiler manual](https://github.com/mitgor/i960-rtems/blob/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/65123004-compiler-users-manual.pdf) | 366 | C data layout and calling conventions in chapter 7 |
| 484290006 | [MON960](https://github.com/mitgor/i960-rtems/blob/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/484290006-mon960.pdf) | 256 | Monitor and target debugging |
| 485276007 | [i960 assembler guide](https://github.com/mitgor/i960-rtems/blob/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/485276007-i960-assembler.pdf) | 243 | Syntax, directives, operands, instructions and pseudo-ops |
| 485544006 | [i960 tools introduction](https://github.com/mitgor/i960-rtems/blob/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/485544006-tools-getting-started.pdf) | 36 | Historical development environment |
| 485546005 | [GDB960](https://github.com/mitgor/i960-rtems/blob/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/485546005-gdb960.pdf) | 282 | Source and assembly debugging |
| 63270805 | [QuickVal](https://github.com/mitgor/i960-rtems/blob/1b5617c57d8508073d1017426043f6e8870f1d66/docs/reference/intel-i960/63270805-quickval-getting-started.pdf) | 432 | Validation environment and examples |
