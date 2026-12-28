/* All builds run in the same worker against the same buffers.
   The assembly marker reports ranges and results to a private trace build. */
#include "data.h"
typedef unsigned U;
typedef U (*Codec)(U *, U, U *, U *);
typedef struct { Codec encode, decode; U *lo, *hi; } Build;
#define DECLARE(v) extern U v##_gz_encode(U *,U,U *,U *), v##_gz_decode(U *,U,U *,U *), v##_lo[], v##_hi[]
DECLARE(gcc);
DECLARE(hot);
DECLARE(o3);
DECLARE(o3u);
DECLARE(ir);
#define ROW(v) { v##_gz_encode, v##_gz_decode, v##_lo, v##_hi }
extern U ir960_compile_c(U *);
extern void gzip_mark(U phase, U *lo, U *hi, U *data, U n);
static U arena[36000] __attribute__((aligned(16)));
static U input[1024], packed[2049], restored[1025], scratch[1025];
static volatile U *const report=(volatile U *)0xc0001f30u;
#define CHECK(test) do { if (!(test)) { report[3] = __LINE__; return 0; } } while (0)

int gzip_benchmark(void)
{
    static Build versions[] = {ROW(gcc),ROW(hot),ROW(o3),ROW(o3u),ROW(ir),{0,0,0,0}};
    U i, j, v, n, words;
    Build *b;
    for (i=0; codec[i]; ++i) arena[2048+i]=(unsigned char)codec[i];
    words=ir960_compile_c(arena);
    report[0]=words;
    report[1]=arena[5];
    CHECK(words && words<=12000 && arena[8]==14);
    CHECK(arena[128+9]-24000 < words && arena[128+13]-24000 < words);
    versions[5].lo=arena+24000;
    versions[5].hi=versions[5].lo+words;
    versions[5].encode=(Codec)(arena+arena[128+9]);
    versions[5].decode=(Codec)(arena+arena[128+13]);
    for (v=0; v<6; ++v) {
        b=&versions[v];
        report[1]=v;
        for (j=0; j<4; ++j) {
            report[2]=j;
            for (i=0; i<1024; ++i) input[i]=cases[j][i];
            for (i=0; i<2049; ++i) packed[i]=0xdeadbeef;
            for (i=0; i<1025; ++i) scratch[i]=restored[i]=0xdeadbeef;
            gzip_mark(1,b->lo,b->hi,input,4096);
            n=b->encode(input,4096,packed,scratch);
            gzip_mark(2,b->lo,b->hi,packed,n);
            CHECK(n>=20 && n<=8192 && packed[2048]==0xdeadbeef);
            CHECK(scratch[1024]==0xdeadbeef);
            CHECK(b->decode(packed,n,restored,scratch)==1);
            gzip_mark(3,b->lo,b->hi,restored,4096);
            CHECK(restored[1024]==0xdeadbeef && scratch[1024]==0xdeadbeef);
            for (i=0; i<1024; ++i) {
                CHECK(input[i]==cases[j][i] && restored[i]==cases[j][i]);
            }
        }
    }
    report[3]=0x475a4950;
    return 1;
}
