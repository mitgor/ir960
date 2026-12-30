// Replay a JT data trace against different placements of private zero-fill objects.
// Each reference uses a byte address with bit 31 set for stores, followed by PC.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <numeric>
#include <random>
#include <tuple>
#include <vector>

struct Object { unsigned start, size, align; };
struct Ref { uint32_t offset, id; };
using Order = std::vector<unsigned>;
using Score = std::tuple<uint64_t, uint64_t, unsigned>;

static Score score(const std::vector<Ref>& trace, const Order& bases, unsigned span) {
    struct Line { unsigned tag = UINT32_MAX, words = 0; };
    std::array<Line, 256> cache{};
    uint64_t read = 0, write = 0;
    for (auto ref : trace) {
        const unsigned addr = bases[ref.id] + ref.offset;
        const unsigned tag = (addr & 0x7fffffff) >> 4;
        auto& line = cache[tag & 255];
        if (addr >> 31) {
            // No write allocation or word validation by stores.
            write += line.tag != tag;
        } else {
            const unsigned word = 1u << ((addr >> 2) & 3);
            if (line.tag != tag) line = {tag, 0};
            read += !(line.words & word);
            line.words |= word;
        }
    }
    return {read + write, read, span};
}

int main(int argc, char **argv) {
    const bool slide = argc == 2 && !std::strcmp(argv[1], "--slide");
    if (argc != 1 && !slide) return 1;
    unsigned n, rounds;
    if (scanf("%u%u", &n, &rounds) != 2 || (slide ? n != 1 : n < 2) || n > 4096 || rounds > 100000) return 1;
    std::vector<Object> objects(n);
    Order bases(n + 1), best(n);
    unsigned end = 0;
    for (unsigned i = 0; i < n; ++i) {
        auto& o = objects[i];
        if (scanf("%u%u%u", &o.start, &o.size, &o.align) != 3 ||
            !o.size || (o.align != 4 && o.align != 16) || o.start % o.align ||
            o.start < end || uint64_t(o.start) + o.size > 0x40000000) return 2;
        bases[i] = o.start;
        end = o.start + o.size;
    }
    if (getchar() != '\n') return 3;
    const auto base = bases[0];
    std::vector<Ref> trace;
    uint32_t words[2];
    while (auto bytes = fread(words, 1, sizeof(words), stdin)) {
        if (bytes != 8) return 4;
        unsigned addr = words[0] & 0x7fffffff;
        unsigned id = n; // Static addresses use the zero base.
        if (base <= addr && addr < end) {
            id = std::upper_bound(bases.begin(), bases.begin()+n, addr) - bases.begin() - 1;
            if (addr - bases[id] >= objects[id].size) return 5;
        }
        trace.push_back({words[0] - bases[id], id});
    }
    if (trace.empty() || ferror(stdin)) return 6;
    auto initial = score(trace, bases, end-base), low = initial;
    if (slide) {
        // Move one contiguous static range relative to fixed code, heap and stack.
        // Cover every set index exactly once, preferring less padding on ties.
        if (base % 16 || end > 0x40000000 - 4080) return 2;
        for (unsigned pad = 16; pad < 4096; pad += 16) {
            bases[0] = base + pad;
            auto trial = score(trace, bases, end - base + pad);
            if (std::get<0>(trial) < std::get<0>(low)) low = trial;
        }
        for (auto s : {initial, low}) {
            auto [total, reads, length] = s;
            printf("%llu %llu %u\n", (unsigned long long)reads,
                   (unsigned long long)(total-reads), length - (end-base));
        }
        return 0;
    }
    std::iota(best.begin(), best.end(), 0);
    std::mt19937 rng(960);
    for (unsigned i = 0; i < rounds; ++i) {
        Order order = best;
        unsigned a = rng()%n, b = rng()%n;
        if (a == b) continue;
        if (i & 1) std::swap(order[a], order[b]);
        else {
            auto k = order[a];
            order.erase(order.begin() + a);
            order.insert(order.begin() + b, k);
        }
        auto next = base;
        for (auto id : order) {
            const auto& o = objects[id];
            bases[id] = (next + o.align - 1) & ~(o.align - 1);
            next = bases[id] + o.size;
        }
        if (next > end) continue;
        auto trial = score(trace, bases, next-base);
        if (trial < low) {
            low = trial;
            best = order;
        }
    }
    for (auto s : {initial, low}) {
        auto [total, reads, length] = s;
        printf("%llu %llu %u\n", (unsigned long long)reads,
               (unsigned long long)(total-reads), length);
    }
    for (auto id : best) printf("%u\n", id);
}
