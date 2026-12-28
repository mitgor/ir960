/* Executed by the Classic API worker before its five-tick sleep. */
#include "native.h"
#include "input.h"

typedef unsigned U;
typedef unsigned char Byte;
static U code[4096] __attribute__((aligned(16)));
static U input[1024], output[1024];
static Byte map[256];
static volatile U *const report = (volatile U *)0xc0001f30u;
static struct ir960_formats generated;
static U count, bytes, calls, cursor;

static U *compile(const char *text)
{
    U *entry = code + cursor;
    U n = ir960_compile(text, entry, 4096 - cursor, count < 2 ? 0 : &generated);
    if (!n) return 0;
    cursor += (n + 3) & ~3u;
    bytes += 4*n;
    report[0] = ++count;
    report[1] = bytes;
    return entry;
}

static U hash(const Byte *s, U n, U seed)
{
    while (n--) seed = (seed ^ *s++) * 16777619u;
    return seed;
}

#define CHECK(expr) do { if (!(expr)) { report[3] = __LINE__; return 0; } } while (0)
#define PASS() (report[2] = ++calls)

int ir960_selftest(void)
{
    U i, n, seed = 2166136261u;
    Byte *src = (Byte *)input, *dst = (Byte *)output;
    U (*ring)(U,U,U), (*ready)(U), (*fnv)(Byte *,U), (*stage)(Byte *,Byte *,U);
    U (*checked)(U *,U *,U);
    void (*copy)(U *,U *), (*column)(Byte *,Byte *,Byte *,U,U,U);
    generated.reg = (ir960_encoder)compile(src_ir960_reg);
    generated.mem = (ir960_encoder)compile(src_ir960_mem);
    CHECK(generated.reg && generated.mem);
    CHECK(generated.reg(0x592,5,4,4) == ir960_reg(0x592,5,4,4));
    PASS();
    CHECK(generated.mem(0x92,4,31,128) == ir960_mem(0x92,4,31,128));
    PASS();
    /* All subsequent compiles use the two just-compiled encoders. */
    ring = (U (*)(U,U,U))compile(src_ring_space);
    CHECK(ring);
    for (i = 0; i < 32; ++i) {
        CHECK(ring(i,7,31) == ((7-i-1)&31));
        PASS();
    }
    ready = (U (*)(U))compile(src_ready_index);
    CHECK(ready && ready(0) == 32);
    PASS();
    for (i = 0; i < 32; ++i) {
        CHECK(ready(1u << i) == i);
        PASS();
    }
    for (i = 0; i < 4096; ++i) src[i] = i*73 + 19;
    for (i = 0; i < 256; ++i) map[i] = 255-i;
    fnv = (U (*)(Byte *,U))compile(src_frame_fnv);
    stage = (U (*)(Byte *,Byte *,U))compile(src_stage_frame);
    CHECK(fnv && stage);
    for (n = 0; n <= 37; ++n) {
        CHECK(fnv(src,n) == hash(src,n,seed));
        PASS();
        CHECK(stage(dst,src,n) == hash(src,n,seed));
        for (i = 0; i < n; ++i) CHECK(dst[i] == src[i]);
        CHECK(!dst[n]);
        PASS();
    }
    column = (void (*)(Byte *,Byte *,Byte *,U,U,U))compile(src_column);
    CHECK(column);
    column(dst,src,map,0,65536,9);
    for (i = 0; i < 9; ++i) CHECK(dst[320*i] == map[src[i]]);
    PASS();
    copy = (void (*)(U *,U *))compile(src_copy_page);
    CHECK(copy);
    copy(output,input);
    for (i = 0; i < 1024; ++i) { CHECK(output[i] == input[i]); output[i] = 0; }
    PASS();
    checked = (U (*)(U *,U *,U))compile(src_checked_page);
    CHECK(checked && checked(output,input,seed) == hash(src,4096,seed));
    for (i = 0; i < 1024; ++i) CHECK(output[i] == input[i]);
    PASS();
    report[3] = 0x49523936;
    return 1;
}
