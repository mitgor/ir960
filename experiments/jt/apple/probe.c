__attribute__((noinline)) unsigned packed(const unsigned *p, unsigned i) {
 return (p[i>>2] >> ((i&3)*8)) & 255;
}
__attribute__((noinline)) unsigned direct(const unsigned *p, unsigned i) {
 return ((const unsigned char *)p)[i];
}
__attribute__((noinline)) unsigned choose(unsigned x, unsigned y) {
 return x < 42 ? x : y;
}
__attribute__((noinline)) void match(unsigned char *p, unsigned i, unsigned d, unsigned n){
 while (n--) { p[i]=p[i-d]; ++i; }
}
int main(int argc, char **argv){
 unsigned a[16]; unsigned char *b=(unsigned char *)a;
 for (unsigned i=0;i<16;++i) a[i]=0x12345678u*i+argc;
 for (unsigned i=0;i<64;++i) if(packed(a,i)!=direct(a,i))return 1;
 for(unsigned d=1;d<=8;d++){
   for(unsigned i=0;i<d;i++)b[i]=i;
   match(b,d,d,64-d);
   for(unsigned i=0;i<64;i++) if (b[i]!=i%d) return 2;
 }
 return choose(argc,42)!=1;
}
