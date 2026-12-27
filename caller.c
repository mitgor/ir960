/* Always compiled by patched GCC, including when the callees come from IR960. */
typedef unsigned int u32;
extern u32 ready_index(u32);
extern u32 ring_space(u32, u32, u32);
extern u32 checked_page(volatile u32 *, const volatile u32 *, u32);

u32 invoke(volatile u32 *dst, const volatile u32 *src, u32 seed) {
    u32 h = checked_page(dst, src, seed);
    u32 bit = ready_index(seed);
    return h ^ ring_space(bit, seed, 255);
}
