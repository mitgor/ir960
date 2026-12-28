/* Register allocation for the bootstrap compiler's private instruction
   stream. The parser is finished, so reuse its input area as a PC map.
   Only local i960 registers survive calls without explicit saves. */
unsigned slotid(unsigned w)
{
    unsigned op;
    op = w >> 24;
    if ((op == 144) | (op == 146)) {
        if ((w & 0x7f000) == 0x7e000) return ((w & 4095)-64) >> 2;
    }
    return 64;
}

unsigned literal(unsigned w)
{
    return w == 0x8c203000;
}

unsigned control(unsigned w)
{
    unsigned op;
    op = w >> 24;
    return (op == 8) | (op == 9) | (op == 18);
}

unsigned target(unsigned pc, unsigned w)
{
    unsigned d;
    d = (w & 0xffffff) >> 2;
    if (d >= 2097152) d = d-4194304;
    return pc+d;
}

/* Rank the 32 locals and 32 temporary slots independently per function.
   Scratch registers r4..r6, the frame and the return state stay reserved. */
unsigned assign(unsigned *m, unsigned pc, unsigned end)
{
    unsigned i;
    unsigned s;
    unsigned best;
    unsigned r;
    i = 0;
    while (i < 128) {
        m[1792+i] = 0;
        i = i+1;
    }
    while (pc < end) {
        s = slotid(m[pc]);
        if (s < 64) m[1792+s] = m[1792+s]+1;
        pc = pc+1+literal(m[pc]);
    }
    r = 7;
    while (r <= 16) {
        best = 0;
        i = 0;
        while (i < 64) {
            if (m[1792+i] > best) {
                best = m[1792+i];
                s = i;
            }
            i = i+1;
        }
        if (best == 0) return 1;
        m[1792+s] = 0;
        m[1856+s] = r;
        if (r == 16) m[1856+s] = 3;
        r = r+1;
    }
    return 1;
}

unsigned promote(unsigned *m, unsigned w)
{
    unsigned s;
    unsigned r;
    unsigned v;
    s = slotid(w);
    if (s >= 64) return w;
    r = m[1856+s];
    if (r == 0) return w;
    v = (w >> 19) & 31;
    if ((w >> 24) == 144) return ir960_reg(1484,r,0,v) | 4096;
    return ir960_reg(1484,v,0,r) | 4096;
}

/* Fold a scratch-register transfer into its sole consumer. No fusion
   across a control-flow entry, a displacement word or a call. */
unsigned fuse(unsigned prev, unsigned w)
{
    unsigned op;
    unsigned r;
    unsigned dst;
    op = w >> 24;
    if ((prev & 0xff07ffe0) == 0x5c001600) {
        r = prev & 31;
        dst = (prev >> 19) & 31;
        if (dst == 5) {
            if ((op == 88) | (op == 89) | (op == 112)) return (w & 0xfff83fff) | (r << 14);
            if ((op == 90) & ((w & 31) == 5)) return (w & 0xffffffe0) | r;
            if ((op == 144) | (op == 146)) {
                if (((w >> 14) & 31) == 5) return (w & 0xfff83fff) | (r << 14);
            }
        }
        if (dst == 4) {
            if ((w & 0xff07ffff) == 0x5c001604) return (w & 0xffffffe0) | r;
        }
    }
    /* A store to a promoted slot consumes the result in r4. Assignments,
       returns and pushes all end its lifetime. */
    if ((w & 0xff07ffff) == 0x5c001604) {
        op = prev >> 24;
        if (((prev >> 19) & 31) == 4) {
            if ((op == 88) | (op == 89) | (op == 112) | (op == 144) |
                (op == 92) | ((op >= 33) & (op <= 38))) {
                return (prev & 0xff07ffff) | (w & 0xf80000);
            }
        }
    }
    return 0;
}

unsigned ir960_compile_c(unsigned *m)
{
    unsigned n;
    unsigned i;
    unsigned pc;
    unsigned dest;
    unsigned end;
    unsigned next;
    unsigned f;
    unsigned w;
    unsigned prior;
    unsigned merged;
    n = ir960_stack(m);
    if (n == 0) return 0;
    end = 24000+n;
    i = 0;
    while (i <= n) {
        m[2048+i] = 0;
        i = i+1;
    }
    pc = 24000;
    while (pc < end) {
        w = m[pc];
        if (control(w)) m[target(pc,w)-21952] = 1;
        pc = pc+1+literal(w);
    }
    pc = 24000;
    dest = pc;
    f = 0;
    next = pc;
    prior = 0;
    while (pc < end) {
        if (pc == next) {
            m[128+f] = dest;
            f = f+1;
            next = end;
            if (f < m[8]) next = m[128+f];
            assign(m,pc,next);
            prior = 0;
        }
        if (m[pc-21952]) prior = 0;
        m[pc-21952] = dest;
        w = promote(m,m[pc]);
        if (control(w)) w = (w & 0xff000000) | target(pc,w);
        merged = fuse(prior,w);
        if (merged) {
            dest = dest-1;
            w = merged;
        }
        m[dest] = w;
        prior = w;
        if (literal(w)) {
            pc = pc+1;
            dest = dest+1;
            m[dest] = m[pc];
            prior = 0;
        }
        pc = pc+1;
        dest = dest+1;
    }
    m[end-21952] = dest;
    pc = 24000;
    while (pc < dest) {
        w = m[pc];
        if (control(w)) {
            m[pc] = w & 0xff000000;
            patch(m,pc,m[(w & 0xffffff)-21952]);
        }
        pc = pc+1+literal(w);
    }
    m[4] = dest;
    m[10] = m[127+m[8]];
    return dest-24000;
}
