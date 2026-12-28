/* Compile these independent routines with the rebuilt compiler in RAM. */
unsigned ring_space(unsigned head, unsigned tail, unsigned mask)
{
    return (tail - head - 1) & mask;
}

unsigned ready_index(unsigned mask)
{
    unsigned i;
    if (mask == 0) return 32;
    i = 0;
    while ((mask & 1) == 0) {
        mask = mask >> 1;
        i = i+1;
    }
    return i;
}

unsigned checked_page(unsigned *dst, unsigned *src, unsigned h)
{
    unsigned i;
    unsigned v;
    i = 0;
    while (i < 1024) {
        v = src[i];
        dst[i] = v;
        h = (h ^ (v & 255)) * 16777619;
        h = (h ^ ((v >> 8) & 255)) * 16777619;
        h = (h ^ ((v >> 16) & 255)) * 16777619;
        h = (h ^ (v >> 24)) * 16777619;
        i = i+1;
    }
    return h;
}
