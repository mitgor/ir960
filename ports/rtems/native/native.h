#ifndef IR960_NATIVE_H
#define IR960_NATIVE_H

typedef unsigned (*ir960_encoder)(unsigned, unsigned, unsigned, unsigned);
struct ir960_formats { ir960_encoder reg, mem; };
extern unsigned ir960_mem(unsigned, unsigned, unsigned, unsigned);
extern unsigned ir960_reg(unsigned, unsigned, unsigned, unsigned);

/* Non-reentrant. One trusted, host-validated word/pointer FTLC export per
   call. The destination must be word-aligned, writable and non-overlapping.
   Returns words emitted, or zero on failure (discard the entire buffer). */
unsigned ir960_compile(const char *text, unsigned *out, unsigned capacity,
                       const struct ir960_formats *formats);

#endif
