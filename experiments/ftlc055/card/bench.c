/* Returning RAM1 call. The native RTEMS service owns the control page.
 * Publish phase changes only. Never wait for the host or touch peripherals. */
typedef unsigned U;
typedef U (*Codec)(U *, U, U *, U *);
extern U ir_gz_encode(U *,U,U *,U *), ir_gz_decode(U *,U,U *,U *);
extern U o3u_gz_encode(U *,U,U *,U *), o3u_gz_decode(U *,U,U *,U *);
#include "inputs.h"
static U packed[2049], restored[1025], scratch[1025];
static Codec enc[] = {ir_gz_encode, o3u_gz_encode};
static Codec dec[] = {ir_gz_decode, o3u_gz_decode};

static void mark(volatile U *ctl, U phase)
{
    __asm__ volatile ("syncf" ::: "memory");
    ctl[40] = phase;
    __asm__ volatile ("syncf" ::: "memory");
}

U accele160_app1_main(volatile U *ctl)
{
    U v, j, i, r, k, n, rep, phase = 0;
    packed[2048] = restored[1024] = scratch[1024] = 0xa59c12c3;
    mark(ctl, 0x49520000);
    /* Compare every output byte to the independently verified members. */
    for (v = 0; v < 2; v++) {
        for (j = 0; j < 4; j++) {
            n = enc[v](raw[j], 4096, packed, scratch);
            if (n != sizes[j]) return 0xe0010000 + 16*v + j;
            for (i = 0; i < n; i++)
                if (((unsigned char *)packed)[i] != ((unsigned char *)members[j])[i])
                    return 0xe0020000 + 16*v + j;
            if (dec[v](packed, n, restored, scratch) != 1)
                return 0xe0030000 + 16*v + j;
            for (i = 0; i < 1024; i++)
                if (restored[i] != raw[j][i]) return 0xe0040000 + 16*v + j;
            if (packed[2048] != 0xa59c12c3 || restored[1024] != 0xa59c12c3 ||
                scratch[1024] != 0xa59c12c3) return 0xe0050000 + 16*v + j;
        }
    }
    for (r = 0; r < 4; r++) {
        for (k = 0; k < 2; k++) {
            v = k ^ (r == 1 || r == 2);
            mark(ctl, 0x49520000 + ++phase);
            for (rep = 0; rep < REPS; rep++)
                for (j = 0; j < 4; j++)
                    if (enc[v](raw[j], 4096, packed, scratch) != sizes[j])
                        return 0xe0060000 + 16*v + j;
            mark(ctl, 0x49520000 + ++phase);
            for (rep = 0; rep < REPS; rep++)
                for (j = 0; j < 4; j++)
                    if (dec[v](members[j], sizes[j], restored, scratch) != 1)
                        return 0xe0070000 + 16*v + j;
        }
    }
    mark(ctl, 0x49520011);
    if (packed[2048] != 0xa59c12c3 || restored[1024] != 0xa59c12c3 ||
        scratch[1024] != 0xa59c12c3) return 0xe0080000;
    return 0x96010555;
}
