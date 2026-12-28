/* Freestanding IR960 word backend. See spill.py for the stack/edge algorithm.
   No allocator, filesystem, assembler or relocation service required. */
#include "native.h"

typedef unsigned U;
static struct ir960_formats enc;
typedef char require_word[sizeof(U) == 4 ? 1 : -1];

enum { BLOCKS = 16, OPS = 160, VARS = 160, INPUTS = 4, FP = 31 };
enum { ARG, PHI, BR, COND, RET, ALU, CMP, LOAD, STORE, CAST, READ4, WRITE4 };
struct opcode { const char *name; U kind, code; };
static const struct opcode table[] = {
    {"Arg", ARG, 0}, {"Phi", PHI, 0}, {"Br", BR, 0},
    {"CondBr", COND, 0}, {"Ret", RET, 0},
    {"Add", ALU, 0x590}, {"Sub", ALU, 0x592}, {"Mul", ALU, 0x701},
    {"Xor", ALU, 0x586}, {"And", ALU, 0x581}, {"Or", ALU, 0x587},
    {"Shr", ALU, 0x598}, {"Shl", ALU, 0x59c},
    /* Bit 3 selects signed compare. Low bits are the TEST mask. */
    {"Eq", CMP, 2}, {"Ne", CMP, 5}, {"Uge", CMP, 3}, {"Ult", CMP, 4},
    {"Slt", CMP, 12}, {"Sge", CMP, 11},
    {"Trunc", CAST, 0}, {"ZExt", CAST, 0},
    {"Load.i8", LOAD, 0x80}, {"Store.i8", STORE, 0x82},
    {"Load.i32", LOAD, 0x90}, {"Store.i32", STORE, 0x92},
    {"Syscall.volatile_read4", READ4, 0x90},
    {"Syscall.volatile_write4", WRITE4, 0x92}
};

typedef struct { U value, variable; } Ref;
typedef struct {
    U kind, code, dst, count, label[INPUTS];
    Ref src[INPUTS];
} Op;
static Op ops[OPS];
static U first[BLOCKS], pc[BLOCKS], defined[VARS], used[VARS];
static U order[BLOCKS], blocks, nops, failed;
static const char *p;
static U *words, limit, pos, jumps[2 * BLOCKS], targets[2 * BLOCKS], njumps;

static int take(const char *token)
{
    const char *q = p;
    while (*token) if (*q++ != *token++) return 0;
    p = q;
    return 1;
}

static U number(void)
{
    U n = 0, digit;
    if (*p < '0' || *p > '9') failed = 1;
    while (*p >= '0' && *p <= '9') {
        digit = *p++ - '0';
        if (n > 429496729u || (n == 429496729u && digit > 5)) failed = 1;
        n = n * 10 + digit;
    }
    return n;
}

static U index_of(const char *prefix, U max)
{
    U v;
    if (!take(prefix)) failed = 1;
    v = number();
    if (v >= max) {
        failed = 1;
        return 0;
    }
    return v;
}

static void operand(Ref *r)
{
    if (*p == '%') {
        r->variable = 1;
        r->value = index_of("%", VARS);
        used[r->value] = 1;
    } else {
        int negative = take("-");
        r->variable = 0;
        r->value = number();
        if (negative) r->value = 0 - r->value;
    }
}

static int instruction(Op *o)
{
    U i, k, assign = *p == '%';
    if (assign) {
        o->dst = index_of("%", VARS);
        if (defined[o->dst] || !(take(":i32 = ") || take(":i64 = "))) return 0;
        defined[o->dst] = 1;
    }
    for (i = 0; i < sizeof(table)/sizeof(table[0]); ++i)
        if (take(table[i].name)) break;
    if (i == sizeof(table)/sizeof(table[0])) return 0;
    k = o->kind = table[i].kind;
    o->code = table[i].code;
    if (assign != (k != STORE && k != BR && k != COND && k != RET)) return 0;
    o->count = 0;
    if (k == RET && *p == '\n') return 1;
    if (!take(" ")) return 0;
    if (k == ARG) o->code = index_of("#", 8);
    else if (k == PHI) {
        do {
            i = o->count++;
            if (i >= INPUTS) return 0;
            o->label[i] = index_of("[b", BLOCKS);
            if (!take(": ")) return 0;
            operand(&o->src[i]);
            if (!take("]")) return 0;
        } while (take(", "));
    } else if (k == BR) o->label[0] = index_of("b", BLOCKS);
    else {
        if ((k == READ4 || k == WRITE4) && !take("0, ")) return 0;
        operand(&o->src[0]);
        o->count = 1;
        if (k == COND) {
            for (i = 0; i < 2; ++i) o->label[i] = index_of(", b", BLOCKS);
        } else if (k == ALU || k == CMP || k == STORE || k == WRITE4) {
            if (!take(", ")) return 0;
            operand(&o->src[1]);
            o->count = 2;
        }
    }
    return !failed;
}

static int parse(void)
{
    U i, b, k, ended = 1, body = 0;
    for (i = 0; i < VARS; ++i) defined[i] = used[i] = 0;
    for (i = 0; i < BLOCKS; ++i) first[i] = OPS;
    nops = blocks = 0;
    if (!take("func __ftl_export.")) return 0;
    while (*p && *p != '\n' && *p != '{') ++p;
    if (!take("{\n")) return 0;
    while (*p != '}') {
        if (*p == 'b') {
            b = index_of("b", BLOCKS);
            if (failed || !ended || first[b] != OPS || !take(":")) return 0;
            order[blocks++] = b;
            first[b] = nops;
            ended = body = 0;
            if (take("  ;")) while (*p && *p != '\n') ++p;
        } else {
            if (ended || nops >= OPS || !take("  ") || !instruction(&ops[nops])) return 0;
            k = ops[nops++].kind;
            if (k == PHI && (body || blocks == 1)) return 0;
            if (k != PHI) body = 1;
            ended = k == BR || k == COND || k == RET;
        }
        if (!take("\n")) return 0;
    }
    ++p;
    take("\n");
    for (i = 0; i < VARS; ++i) if (used[i] && !defined[i]) return 0;
    return ended && blocks && !*p && !failed;
}

static void emit(U word)
{
    if (pos >= limit) failed = 1;
    else words[pos++] = word;
}

static U slot(U v) { return 64 + 4*v; }

static void read_ref(const Ref *r, U reg)
{
    if (r->variable) emit(enc.mem(0x90, reg, FP, slot(r->value)));
    else {
        emit(0x8c003000 | (reg << 19)); /* lda with full displacement */
        emit(r->value);
    }
}

static void edge(U from, U to)
{
    U start = first[to], i, j;
    if (start >= nops || njumps >= 2*BLOCKS) { failed = 1; return; }
    /* Parallel copy, including swaps on a loop backedge. */
    for (i = start; i < nops && ops[i].kind == PHI; ++i) {
        Op *o = &ops[i];
        for (j = 0; j < o->count && o->label[j] != from; ++j) {}
        if (j == o->count) { failed = 1; return; }
        read_ref(&o->src[j], 4);
        emit(enc.mem(0x92, 4, FP, slot(VARS + i - start)));
    }
    for (j = start; j < i; ++j) {
        emit(enc.mem(0x90, 4, FP, slot(VARS + j - start)));
        emit(enc.mem(0x92, 4, FP, slot(ops[j].dst)));
    }
    jumps[njumps] = pos;
    targets[njumps++] = to;
    emit(0x08000000);
}

static void lower(U b, const Op *o)
{
    U k = o->kind, branch, reg = 4;
    if (k == PHI) return;
    if (k == BR) { edge(b, o->label[0]); return; }
    if (k == RET) {
        if (o->count) read_ref(&o->src[0], 16);
        emit(enc.mem(0x8c, 1, FP, 64));
        emit(0x0a000000);
        return;
    }
    if (o->count) read_ref(&o->src[0], 4);
    if (o->count == 2) read_ref(&o->src[1], 5);
    if (k == COND) {
        emit(enc.reg(0x5a0, 0, 4, 0) | 0x2800); /* cmpo 0,r4 */
        branch = pos;
        emit(0x12000000); /* be false */
        edge(b, o->label[0]);
        if (!failed) words[branch] |= 4*(pos - branch);
        edge(b, o->label[1]);
        return;
    }
    if (k == ARG) reg = 16 + o->code;
    else if (k == ALU) emit(enc.reg(o->code, 5, 4, 4));
    else if (k == CMP) {
        emit(enc.reg(0x5a0 + (o->code >> 3), 4, 5, 0) | 0x2000);
        emit(((0x20u + (o->code & 7)) << 24) | (4 << 19));
    } else if (k == LOAD || k == READ4) emit(enc.mem(o->code, 4, 4, 0));
    else if (k == STORE || k == WRITE4) {
        emit(enc.mem(o->code, 5, 4, 0));
        return; /* Host validator disallows uses of volatile write results. */
    }
    emit(enc.mem(0x92, reg, FP, slot(o->dst)));
}

U ir960_compile(const char *text, U *out, U capacity, const struct ir960_formats *formats)
{
    U i, b, j, end;
    enc.mem = formats ? formats->mem : ir960_mem;
    enc.reg = formats ? formats->reg : ir960_reg;
    if (!enc.mem || !enc.reg) return 0;
    p = text;
    words = out;
    limit = capacity;
    failed = pos = njumps = 0;
    if (!text || !out || !capacity || !parse()) return 0;
    /* Reserve one spill and one potential staging slot per SSA id. */
    emit(enc.mem(0x8c, 1, 1, 8*VARS));
    for (i = 0; i < blocks; ++i) {
        b = order[i];
        pc[b] = pos;
        end = i+1 == blocks ? nops : first[order[i+1]];
        for (j = first[b]; j < end && !failed; ++j) lower(b, &ops[j]);
    }
    if (failed) return 0;
    for (i = 0; i < njumps; ++i)
        words[jumps[i]] |= (4*(pc[targets[i]] - jumps[i])) & 0x00ffffff;
    return pos;
}
