unsigned pair(unsigned x) {
    return x == 65 || x == 97;
}

unsigned range(unsigned x) {
    return (x - 'A' < 26) | (x - 'a' < 26);
}

unsigned cases(unsigned x) {
    switch (x) {
    case 0: return 50;
    case 1: return 87;
    case 2: return 4;
    case 3: return 15;
    case 4: return 67;
    case 5: return 90;
    case 6: return 147;
    case 7: return 40;
    case 8: return 77;
    case 9: return 45;
    default: return 85;
    }
}
