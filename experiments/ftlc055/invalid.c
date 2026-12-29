int invalid(void *p) {
    switch (p) {
        case 0: return 1;
        default: return 2;
    }
}
