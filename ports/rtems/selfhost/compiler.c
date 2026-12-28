/* IR960 bootstrap C frontend. This file and native/encode.c together are
   the complete compiler source. Keep the implementation in its own subset.

   m is an array of 36000 words. State uses slots 0..15, local names 16..47,
   function names, entries and arities 64..255, call fixups 256..1791.
   Input starts at 2048 (one byte per word). Output starts at 24000.
   Fields: cursor, token, spelling, number, output, error, temporary depth,
   locals, functions, calls, entry, parser depth. */

unsigned letter(unsigned c)
{
    return ((c >= 'a') & (c <= 'z')) | ((c >= 'A') & (c <= 'Z')) | (c == '_');
}

unsigned digit(unsigned c)
{
    return (c >= '0') & (c <= '9');
}

/* Keywords have their own tokens. Other names are compared in full. */
unsigned keyword(unsigned *m, unsigned p, unsigned n)
{
    if (n == 2) {
        if ((m[p] == 'i') & (m[p+1] == 'f')) return 302;
    }
    if (n == 5) {
        if ((m[p] == 'w') & (m[p+1] == 'h') & (m[p+2] == 'i') &
            (m[p+3] == 'l') & (m[p+4] == 'e')) return 303;
    }
    if (n == 6) {
        if ((m[p] == 'r') & (m[p+1] == 'e') & (m[p+2] == 't') &
            (m[p+3] == 'u') & (m[p+4] == 'r') & (m[p+5] == 'n')) return 304;
    }
    if (n == 8) {
        if ((m[p] == 'u') & (m[p+1] == 'n') & (m[p+2] == 's') &
            (m[p+3] == 'i') & (m[p+4] == 'g') & (m[p+5] == 'n') &
            (m[p+6] == 'e') & (m[p+7] == 'd')) return 305;
    }
    return 300;
}

unsigned hexval(unsigned c)
{
    if (digit(c)) return c-48;
    if ((c >= 'a') & (c <= 'f')) return c-87;
    if ((c >= 'A') & (c <= 'F')) return c-55;
    return 16;
}

unsigned lex(unsigned *m)
{
    unsigned p;
    unsigned a;
    unsigned b;
    unsigned n;
    unsigned more;
    p = m[0];
    more = 1;
    while (more) {
        while ((m[p] != 0) & (m[p] <= 32)) p = p+1;
        more = (m[p] == '/') & (m[p+1] == '*');
        if (more) {
            p = p+2;
            while ((m[p] != '*') | (m[p+1] != '/')) {
                if (m[p] == 0) {
                    m[5] = 1;
                    return 0;
                }
                p = p+1;
            }
            p = p+2;
        }
    }
    m[2] = p;
    a = m[p];
    b = m[p+1];
    if (letter(a)) {
        p = p+1;
        while (letter(m[p]) | digit(m[p])) p = p+1;
        m[0] = p;
        return keyword(m,m[2],p-m[2]);
    }
    if ((a == '0') & (b == 'x')) {
        n = 0;
        p = p+2;
        if (hexval(m[p]) == 16) m[5] = 19;
        while (hexval(m[p]) < 16) {
            n = n*16 + hexval(m[p]);
            p = p+1;
        }
        m[3] = n;
        m[0] = p;
        return 301;
    }
    if (digit(a)) {
        n = 0;
        while (digit(m[p])) {
            n = n*10 + m[p]-48;
            p = p+1;
        }
        m[3] = n;
        m[0] = p;
        return 301;
    }
    if (a == 39) {
        if ((b == 0) | (m[p+2] != 39)) m[5] = 2;
        m[0] = p+3;
        m[3] = b;
        return 301;
    }
    m[0] = p+2;
    if (b == '=') {
        if (a == '=') return 256;
        if (a == '!') return 257;
        if (a == '<') return 258;
        if (a == '>') return 259;
    }
    if ((a == '<') & (b == '<')) return 260;
    if ((a == '>') & (b == '>')) return 261;
    m[0] = p + (a != 0);
    return a;
}

unsigned take(unsigned *m, unsigned t)
{
    if (m[5]) return 0;
    if (m[1] != t) return 0;
    m[1] = lex(m);
    return 1;
}

unsigned need(unsigned *m, unsigned t)
{
    if (take(m,t)) return 1;
    if (m[5] == 0) m[5] = 3;
    return 0;
}

unsigned same(unsigned *m, unsigned a, unsigned b)
{
    unsigned x;
    unsigned y;
    x = m[a];
    y = m[b];
    while (letter(x) | digit(x)) {
        if (x != y) return 0;
        a = a+1;
        b = b+1;
        x = m[a];
        y = m[b];
    }
    return (letter(y) | digit(y)) == 0;
}

unsigned findname(unsigned *m, unsigned base, unsigned count, unsigned name)
{
    unsigned i;
    i = 0;
    while (i < count) {
        if (same(m,m[base+i],name)) return i;
        i = i+1;
    }
    return count;
}

unsigned emit(unsigned *m, unsigned word)
{
    unsigned p;
    p = m[4];
    if (p >= 36000) {
        m[5] = 4;
        return 0;
    }
    m[p] = word;
    m[4] = p+1;
    return p;
}

unsigned patch(unsigned *m, unsigned pos, unsigned target)
{
    if (m[5]) return 0;
    m[pos] = m[pos] | (((target-pos)*4) & 16777215);
    return 1;
}

/* As in IR960's stack backend, fp+64 begins local storage. Locals and
   expression temporaries survive nested calls and register-window spills. */
unsigned push(unsigned *m)
{
    if (m[6] >= 32) {
        m[5] = 5;
        return 0;
    }
    emit(m,ir960_mem(146,4,31,192+m[6]*4));
    m[6] = m[6]+1;
    return 1;
}

unsigned pop(unsigned *m, unsigned reg)
{
    if (m[6] == 0) {
        m[5] = 6;
        return 0;
    }
    m[6] = m[6]-1;
    return emit(m,ir960_mem(144,reg,31,192+m[6]*4));
}

unsigned prec(unsigned op)
{
    if (op == '|') return 1;
    if (op == '^') return 2;
    if (op == '&') return 3;
    if ((op == 256) | (op == 257)) return 4;
    if ((op == '<') | (op == '>') | (op == 258) | (op == 259)) return 5;
    if ((op == 260) | (op == 261)) return 6;
    if ((op == '+') | (op == '-')) return 7;
    if (op == '*') return 8;
    return 0;
}

unsigned binary(unsigned *m, unsigned op)
{
    unsigned code;
    code = 0;
    if (op == '+') code = 1424;
    if (op == '-') code = 1426;
    if (op == '*') code = 1793;
    if (op == '&') code = 1409;
    if (op == '|') code = 1415;
    if (op == '^') code = 1414;
    if (op == 260) code = 1436;
    if (op == 261) code = 1432;
    if (code) return emit(m,ir960_reg(code,4,5,4));
    if (op == 256) code = 2;
    if (op == 257) code = 5;
    if (op == 258) code = 6;
    if (op == 259) code = 3;
    if (op == '<') code = 4;
    if (op == '>') code = 1;
    emit(m,ir960_reg(1440,5,4,0) | 8192);
    return emit(m,((32+code) << 24) | (4 << 19));
}

unsigned expr(unsigned *m, unsigned minp);

unsigned invoke(unsigned *m, unsigned name)
{
    unsigned n;
    unsigned ix;
    if (m[9] >= 512) {
        m[5] = 7;
        return 0;
    }
    n = 0;
    if (m[1] != ')') {
        expr(m,1);
        push(m);
        n = 1;
        while (take(m,',')) {
            expr(m,1);
            push(m);
            n = n+1;
        }
    }
    need(m,')');
    if ((n > 8) | (m[9] >= 512) | m[5]) {
        m[5] = 8;
        return 0;
    }
    ix = 256+3*m[9];
    m[ix] = name;
    m[ix+1] = n;
    while (n) {
        n = n-1;
        pop(m,16+n);
    }
    m[ix+2] = emit(m,9 << 24);
    m[9] = m[9]+1;
    return emit(m,ir960_reg(1484,16,0,4) | 4096);
}

unsigned atom(unsigned *m)
{
    unsigned name;
    unsigned v;
    if (m[5]) return 0;
    if (take(m,'(')) {
        expr(m,1);
        return need(m,')');
    }
    if (m[1] == 301) {
        v = m[3];
        take(m,301);
        if (v < 32) return emit(m,ir960_reg(1484,v,0,4) | 6144);
        emit(m,(140 << 24) | (4 << 19) | 12288);
        return emit(m,v);
    }
    name = m[2];
    if (need(m,300) == 0) return 0;
    if (take(m,'(')) return invoke(m,name);
    v = findname(m,16,m[7],name);
    if (v == m[7]) {
        m[5] = 9;
        return 0;
    }
    if (take(m,'[')) {
        expr(m,1);
        need(m,']');
        emit(m,ir960_mem(144,5,31,64+4*v));
        return emit(m,(144 << 24) | (4 << 19) | (5 << 14) | 7428);
    }
    return emit(m,ir960_mem(144,4,31,64+4*v));
}

unsigned expr(unsigned *m, unsigned minp)
{
    unsigned op;
    unsigned rank;
    if ((m[11] >= 40) | m[5]) {
        m[5] = 10;
        return 0;
    }
    m[11] = m[11]+1;
    atom(m);
    rank = prec(m[1]);
    while ((rank >= minp) & (m[5] == 0)) {
        op = m[1];
        take(m,op);
        push(m);
        expr(m,rank+1);
        pop(m,5);
        binary(m,op);
        rank = prec(m[1]);
    }
    m[11] = m[11]-1;
    return 1;
}

unsigned declare(unsigned *m)
{
    unsigned v;
    v = m[7];
    if ((v >= 32) | (findname(m,16,v,m[2]) != v)) {
        m[5] = 11;
        return 0;
    }
    m[16+v] = m[2];
    m[7] = v+1;
    return need(m,300);
}

unsigned statement(unsigned *m);

unsigned body(unsigned *m)
{
    if (m[11] >= 40) {
        m[5] = 12;
        return 0;
    }
    m[11] = m[11]+1;
    while ((m[1] != '}') & (m[5] == 0)) statement(m);
    m[11] = m[11]-1;
    return need(m,'}');
}

unsigned statement(unsigned *m)
{
    unsigned loop;
    unsigned start;
    unsigned branch;
    unsigned name;
    unsigned v;
    if (m[5]) return 0;
    if (take(m,'{')) return body(m);
    if (take(m,305)) {
        declare(m);
        return need(m,';');
    }
    if (take(m,304)) {
        expr(m,1);
        emit(m,ir960_reg(1484,4,0,16) | 4096);
        emit(m,ir960_mem(140,1,31,64));
        emit(m,10 << 24);
        return need(m,';');
    }
    loop = m[1] == 303;
    if (loop | (m[1] == 302)) {
        take(m,m[1]);
        start = m[4];
        need(m,'(');
        expr(m,1);
        need(m,')');
        emit(m,ir960_reg(1440,0,4,0) | 10240);
        branch = emit(m,18 << 24);
        if (m[11] >= 40) {
            m[5] = 13;
            return 0;
        }
        m[11] = m[11]+1;
        statement(m);
        m[11] = m[11]-1;
        if (loop) patch(m,emit(m,8 << 24),start);
        return patch(m,branch,m[4]);
    }
    name = m[2];
    if (need(m,300) == 0) return 0;
    if (take(m,'(')) {
        invoke(m,name);
        return need(m,';');
    }
    v = findname(m,16,m[7],name);
    if (v == m[7]) {
        m[5] = 14;
        return 0;
    }
    if (take(m,'[')) {
        expr(m,1);
        push(m);
        need(m,']');
        need(m,'=');
        expr(m,1);
        pop(m,6);
        emit(m,ir960_mem(144,5,31,64+4*v));
        emit(m,(146 << 24) | (4 << 19) | (5 << 14) | 7430);
        return need(m,';');
    }
    need(m,'=');
    expr(m,1);
    emit(m,ir960_mem(146,4,31,64+4*v));
    return need(m,';');
}

unsigned function(unsigned *m)
{
    unsigned name;
    unsigned start;
    unsigned ix;
    unsigned n;
    need(m,305);
    name = m[2];
    need(m,300);
    need(m,'(');
    start = m[4];
    emit(m,ir960_mem(140,1,1,256));
    m[7] = 0;
    n = 0;
    while (take(m,305)) {
        take(m,'*');
        declare(m);
        if (n >= 8) {
            m[5] = 15;
            return 0;
        }
        emit(m,ir960_mem(146,16+n,31,64+4*n));
        n = n+1;
        if (take(m,',') == 0) {
            if (m[1] != ')') m[5] = 16;
        }
    }
    need(m,')');
    if (take(m,';')) {
        m[4] = start;
        return 1;
    }
    ix = m[8];
    if ((ix >= 64) | (findname(m,64,ix,name) != ix)) {
        m[5] = 17;
        return 0;
    }
    m[64+ix] = name;
    m[128+ix] = start;
    m[192+ix] = n;
    m[8] = ix+1;
    m[10] = start;
    need(m,'{');
    body(m);
    if (m[m[4]-1] != (10 << 24)) m[5] = 18;
    return 1;
}

unsigned ir960_compile_c(unsigned *m)
{
    unsigned i;
    unsigned f;
    unsigned ix;
    i = 0;
    while (i < 16) {
        m[i] = 0;
        i = i+1;
    }
    m[23997] = 0;
    m[23998] = 0;
    m[23999] = 0;
    m[0] = 2048;
    m[4] = 24000;
    m[1] = lex(m);
    while ((m[1] != 0) & (m[5] == 0)) function(m);
    if (m[5]) return 0;
    i = 0;
    while (i < m[9]) {
        ix = 256+3*i;
        f = findname(m,64,m[8],m[ix]);
        if (f == m[8]) return 0;
        if (m[192+f] != m[ix+1]) return 0;
        patch(m,m[ix+2],m[128+f]);
        i = i+1;
    }
    return m[4]-24000;
}
