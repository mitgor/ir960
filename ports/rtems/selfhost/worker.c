/* Only this harness and the bootstrap compiler are cross-compiled. */
#include "sources.h"
typedef unsigned U;
typedef U (*Compiler)(U *);
extern U ir960_compile_c(U *);
static U arena[36000] __attribute__((aligned(16)));
static U generations[3][12000] __attribute__((aligned(16)));
static U sample[1024] __attribute__((aligned(16)));
static U input[1024], output[1024];
static volatile U *const report = (volatile U *)0xc0001f30u;

#define CHECK(test) do { if (!(test)) { report[3] = __LINE__; return 0; } } while (0)

static void prepare(const char *text)
{
    U i;
    /* Erase the previous symbol tables and output before each compile. */
    for (i = 0; i < 36000; ++i) arena[i] = 0;
    for (i = 0; text[i]; ++i) arena[2048+i] = (unsigned char)text[i];
}

int ir960_bootstrap(void)
{
    U pass, i, n, words = 0, entry = 0, hash = 2166136261u;
    U (*ring)(U,U,U), (*ready)(U), (*page)(U *,U *,U);
    Compiler cc = ir960_compile_c;
    for (pass = 0; pass < 3; ++pass) {
        prepare(compiler_source);
        n = cc(arena);
        report[1] = n;
        report[2] = arena[5];
        CHECK(n && n <= 12000 && arena[10] >= 24000 && arena[10] < 24000+n);
        if (!pass) {
            words = n;
            entry = arena[10]-24000;
        }
        CHECK(words == n && entry == arena[10]-24000);
        for (i = 0; i < n; ++i) {
            U word = arena[24000+i];
            if (pass) CHECK(generations[0][i] == word);
            generations[pass][i] = word;
        }
        cc = (Compiler)&generations[pass][entry];
        report[0] = pass+1;
    }
    /* The third generated compiler parses the separate test program. */
    prepare(sample_source);
    n = cc(arena);
    CHECK(n && n <= 1024 && arena[8] == 3);
    for (i = 0; i < n; ++i) sample[i] = arena[24000+i];
    for (i = 0; i < 3; ++i) CHECK(arena[128+i]-24000 < n);
    ring = (U (*)(U,U,U))&sample[arena[128]-24000];
    ready = (U (*)(U))&sample[arena[129]-24000];
    page = (U (*)(U *,U *,U))&sample[arena[130]-24000];
    for (i = 0; i < 256; ++i) CHECK(ring(i,23,255) == ((23-i-1)&255));
    CHECK(ready(0) == 32);
    for (i = 0; i < 32; ++i) CHECK(ready(1u << i) == i);
    for (i = 0; i < 1024; ++i) input[i] = (i+17)*2654435761u;
    for (i = 0; i < 4096; ++i) hash = (hash ^ ((unsigned char *)input)[i])*16777619u;
    CHECK(page(output,input,2166136261u) == hash);
    for (i = 0; i < 1024; ++i) CHECK(output[i] == input[i]);
    report[2] = n;
    report[3] = 0x960c0003u;
    return 1;
}
