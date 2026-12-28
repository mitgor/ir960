/* Compile these format encoders with IR960 itself. Inputs are checked fields. */
unsigned ir960_reg(unsigned op, unsigned a, unsigned b, unsigned dst)
{
    return ((op >> 4) << 24) | ((op & 15) << 7) | (dst << 19) | (b << 14) | a;
}

unsigned ir960_mem(unsigned op, unsigned reg, unsigned base, unsigned offset)
{
    return (op << 24) | (reg << 19) | (base << 14) | 0x2000 | offset;
}
