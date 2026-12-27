/* Freestanding ILP32 workloads. No C library or assets required. */
typedef unsigned int u32;
typedef unsigned char u8;

u32 frame_fnv(const u8 *src, u32 n) {
    u32 h = 2166136261u;
    while (n--) h = (h ^ *src++) * 16777619u;
    return h;
}

u32 stage_frame(u8 *dst, const u8 *src, u32 n) {
    u32 h = 2166136261u;
    while (n--) {
        u32 v = *src++;
        *dst++ = v;
        h = (h ^ v) * 16777619u;
    }
    return h;
}

void column(u8 *dst, const u8 *texture, const u8 *light, u32 frac, u32 step, u32 n) {
    while (n--) {
        *dst = light[texture[(frac >> 16) & 127]];
        frac += step;
        dst += 320;
    }
}

u32 ready_index(u32 mask) {
    u32 index = 0;
    if (!mask) return 32;
    while (!(mask & 1)) {
        mask >>= 1;
        ++index;
    }
    return index;
}

u32 ring_space(u32 head, u32 tail, u32 mask) {
    return (tail - head - 1) & mask;
}

/* One 4 KiB page of the runner's 16-page frame staging loop. */
void copy_page(volatile u32 *dst, const volatile u32 *src) {
    u32 j;
    for (j = 0; j < 1024; ++j) dst[j] = src[j];
}

u32 checked_page(volatile u32 *dst, const volatile u32 *src, u32 h) {
    u32 j;
    for (j = 0; j < 1024; ++j) {
        u32 v = src[j];
        dst[j] = v;
        h = (h ^ (v & 255)) * 16777619u;
        h = (h ^ ((v >> 8) & 255)) * 16777619u;
        h = (h ^ ((v >> 16) & 255)) * 16777619u;
        h = (h ^ (v >> 24)) * 16777619u;
    }
    return h;
}
