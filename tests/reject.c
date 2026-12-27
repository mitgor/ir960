unsigned upper(unsigned v) {
    return (unsigned)(((unsigned long long)v * v) >> 32);
}

unsigned atomic_read(unsigned *p) {
    return __atomic_load_n(p, __ATOMIC_ACQUIRE);
}
