#include "layout.h"
unsigned clear(struct s *p){ __builtin_clear_padding(p); return sizeof(*p); }
extern int target(int x);
extern int use(const int *);
int forward(int x){ __attribute__((musttail)) return target(x); }
int local(int x){ __attribute__((musttail)) return use(&x); }
unsigned countdown(unsigned n) {
    unsigned sum = 0;
    for (unsigned i = n; i != n - 5; --i) sum += i;
    return sum;
}
unsigned effect(unsigned x, unsigned *p) {
    if (x && ++*p) return *p;
    return 0;
}
unsigned join(unsigned n, unsigned x) {
    unsigned a = 1, b = 2;
    for (unsigned i = 0; i < n; ++i) {
        unsigned t = a;
        a = b;
        b = t + x;
    }
    return a * 16 + b;
}
extern unsigned shared;
unsigned external(void) { return shared; }
extern unsigned touch(unsigned *);
unsigned after(unsigned *p, unsigned y) {
    if (touch(p)) return *p + y;
    return *p - y;
}
unsigned repeated(unsigned x) {
    unsigned y = x * x;
    return y + (y ^ x);
}
unsigned nested_clear(struct nested *p) {
    __builtin_clear_padding(p);
    return sizeof(*p);
}
unsigned bits_clear(struct bits *p) {
    __builtin_clear_padding(p);
    return sizeof(*p);
}
unsigned bounded(int x, unsigned n) {
    unsigned sum = 0;
    for (unsigned i = 0; i < n; ++i) {
        sum += (unsigned)x;
        if (x != (-2147483647 - 1)) --x;
    }
    return sum;
}
extern unsigned callback(unsigned);
extern unsigned optional(unsigned) __attribute__((weak));
unsigned (*saved)(unsigned) = callback;
unsigned apply(unsigned x) { return saved(x); }
unsigned use_optional(unsigned x) { return optional ? optional(x) : x; }
