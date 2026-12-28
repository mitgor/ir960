/* One gzip member with one final fixed-Huffman DEFLATE block.
   The three compilers use this same source, including the CRC and wrapper.
   All arrays hold little-endian packed bytes in 32-bit words. The benchmark
   supplies 4096 input bytes, 8192 compressed bytes and 1024 scratch words. */

unsigned gz_byte(unsigned *a, unsigned i)
{
    return (a[i >> 2] >> ((i & 3) << 3)) & 255;
}

unsigned gz_crc(unsigned *a, unsigned n, unsigned *table)
{
    unsigned x;
    unsigned i;
    unsigned j;
    i = 0;
    while (i < 256) {
        x = i;
        j = 0;
        while (j < 8) {
            x = (x >> 1) ^ ((0 - (x & 1)) & 0xedb88320);
            j = j+1;
        }
        table[i] = x;
        i = i+1;
    }
    x = 0xffffffff;
    i = 0;
    while (i < n) {
        x = table[(x ^ gz_byte(a,i)) & 255] ^ (x >> 8);
        i = i+1;
    }
    return x ^ 0xffffffff;
}

/* Reverse at most nine Huffman bits. */
unsigned gz_rev(unsigned x, unsigned width)
{
    x = ((x & 0x5555) << 1) | ((x >> 1) & 0x5555);
    x = ((x & 0x3333) << 2) | ((x >> 2) & 0x3333);
    x = ((x & 0x0f0f) << 4) | ((x >> 4) & 0x0f0f);
    x = ((x & 255) << 8) | (x >> 8);
    return x >> (16-width);
}

/* Append at most 16 bits, with the low bit first. */
unsigned gz_put(unsigned *out, unsigned p, unsigned value, unsigned width)
{
    unsigned i;
    unsigned shift;
    i = p >> 5;
    shift = p & 31;
    if (shift == 0) out[i] = 0;
    out[i] = out[i] | (value << shift);
    if (shift+width > 32) out[i+1] = value >> (32-shift);
    return p+width;
}

unsigned gz_symbol(unsigned *out, unsigned p, unsigned s)
{
    if (s < 144) return gz_put(out,p,gz_rev(s+48,8),8);
    if (s < 256) return gz_put(out,p,gz_rev(s+256,9),9);
    if (s < 280) return gz_put(out,p,gz_rev(s-256,7),7);
    return gz_put(out,p,gz_rev(s-88,8),8);
}

unsigned gz_length(unsigned *out, unsigned p, unsigned length)
{
    unsigned v;
    unsigned e;
    if (length == 258) return gz_symbol(out,p,285);
    v = length-3;
    if (v < 8) return gz_symbol(out,p,257+v);
    e = 1;
    while ((v >> e) >= 8) e = e+1;
    p = gz_symbol(out,p,257+(e << 2)+(v >> e));
    return gz_put(out,p,v & ((1 << e)-1),e);
}

unsigned gz_distance(unsigned *out, unsigned p, unsigned distance)
{
    unsigned v;
    unsigned e;
    v = distance-1;
    if (v < 4) return gz_put(out,p,gz_rev(v,5),5);
    e = 1;
    while ((v >> e) >= 4) e = e+1;
    p = gz_put(out,p,gz_rev((e << 1)+(v >> e),5),5);
    return gz_put(out,p,v & ((1 << e)-1),e);
}

unsigned gz_match(unsigned *a, unsigned i, unsigned prev, unsigned n)
{
    unsigned k;
    k = 0;
    while ((k < 258) & (i+k < n)) {
        if (gz_byte(a,i+k) != gz_byte(a,prev+k)) return k;
        k = k+1;
    }
    return k;
}

/* One candidate per hash bucket. Zero is the empty position. */
unsigned gz_block(unsigned *a, unsigned n, unsigned *out, unsigned *last)
{
    unsigned i;
    unsigned p;
    unsigned h;
    unsigned k;
    unsigned prev;
    i = 0;
    while (i < 1024) {
        last[i] = 0;
        i = i+1;
    }
    i = 0;
    p = gz_put(out,80,3,3);
    while (i < n) {
        k = 0;
        prev = 0;
        if (i+2 < n) {
            h = (gz_byte(a,i)*251 + gz_byte(a,i+1)*31 + gz_byte(a,i+2)) & 1023;
            prev = last[h];
            last[h] = i+1;
            if (prev) k = gz_match(a,i,prev-1,n);
        }
        if (k >= 3) {
            p = gz_length(out,p,k);
            p = gz_distance(out,p,i+1-prev);
        }
        if (k < 3) {
            p = gz_symbol(out,p,gz_byte(a,i));
            k = 1;
        }
        i = i+k;
    }
    return gz_symbol(out,p,256);
}

unsigned gz_encode(unsigned *a, unsigned n, unsigned *out, unsigned *scratch)
{
    unsigned p;
    unsigned crc;
    if (n > 4096) return 0;
    out[0] = 0x00088b1f;
    out[1] = 0;
    out[2] = 0xff00;
    p = gz_block(a,n,out,scratch);
    p = (p+7) & 0xfffffff8;
    crc = gz_crc(a,n,scratch);
    p = gz_put(out,p,crc & 65535,16);
    p = gz_put(out,p,crc >> 16,16);
    p = gz_put(out,p,n,16);
    p = gz_put(out,p,0,16);
    return p >> 3;
}

unsigned gz_get(unsigned *a, unsigned p, unsigned width)
{
    unsigned i;
    unsigned shift;
    unsigned v;
    i = p >> 5;
    shift = p & 31;
    v = a[i] >> shift;
    if (shift+width > 32) v = v | (a[i+1] << (32-shift));
    return v & ((1 << width)-1);
}

unsigned gz_read_length(unsigned *a, unsigned p, unsigned code)
{
    unsigned e;
    if (code == 285) return 258;
    if (code < 265) return code-254;
    e = ((code-257) >> 2)-1;
    return ((((code-257) & 3)+4) << e) + gz_get(a,p,e)+3;
}

/* Decode the single fixed block produced above. The trailer provides
   lookahead for the final seven-bit end marker. */
unsigned gz_unpack(unsigned *a, unsigned end, unsigned *out, unsigned n)
{
    unsigned p;
    unsigned i;
    unsigned v;
    unsigned code;
    unsigned k;
    unsigned d;
    unsigned e;
    p = 83;
    i = 0;
    while (p < end) {
        v = gz_rev(gz_get(a,p,9),9);
        code = 0;
        if (v < 96) {
            code = 256+(v >> 2);
            p = p+7;
        }
        if ((v >= 96) & (v < 384)) {
            code = (v >> 1)-48;
            p = p+8;
        }
        if ((v >= 384) & (v < 400)) {
            code = (v >> 1)+88;
            p = p+8;
        }
        if (v >= 400) {
            code = v-256;
            p = p+9;
        }
        if (code == 256) return (i == n) & (((p+7) >> 3) == (end >> 3));
        if (code > 285) return 0;
        if (code < 256) {
            if (i >= n) return 0;
            gz_put(out,i << 3,code,8);
            i = i+1;
        }
        if (code > 256) {
            k = gz_read_length(a,p,code);
            if ((code >= 265) & (code < 285)) p = p+(((code-257) >> 2)-1);
            v = gz_rev(gz_get(a,p,5),5);
            if (v > 29) return 0;
            p = p+5;
            d = v+1;
            if (v >= 4) {
                e = (v >> 1)-1;
                d = (((v & 1)+2) << e) + gz_get(a,p,e)+1;
                p = p+e;
            }
            if ((d > i) | (k > n-i)) return 0;
            while (k) {
                gz_put(out,i << 3,gz_byte(out,i-d),8);
                i = i+1;
                k = k-1;
            }
        }
    }
    return 0;
}

unsigned gz_decode(unsigned *a, unsigned size, unsigned *out, unsigned *scratch)
{
    unsigned end;
    unsigned n;
    unsigned crc;
    if ((size < 20) | (size > 8192)) return 0;
    if ((a[0] != 0x00088b1f) | (gz_get(a,80,3) != 3)) return 0;
    end = (size-8) << 3;
    n = gz_get(a,end+32,16);
    if ((n > 4096) | (gz_get(a,end+48,16) != 0)) return 0;
    if (gz_unpack(a,end,out,n) == 0) return 0;
    crc = gz_get(a,end,16) | (gz_get(a,end+16,16) << 16);
    return gz_crc(out,n,scratch) == crc;
}
