// Score link orders against a 512-set, two-way JT instruction cache.
// Read object starts, sizes and alignments in lines followed by a little-endian
// stream of zero-based line numbers. Object zero stays at the image base.
#include <algorithm>
#include <array>
#include <charconv>
#include <cstring>
#include <cstdint>
#include <cstdio>
#include <numeric>
#include <random>
#include <utility>
#include <vector>

struct Object { unsigned start, size, align; };
using Order = std::vector<unsigned>;
using Score = std::pair<uint64_t, unsigned>;
using Trace = std::vector<uint32_t>;

static unsigned place(const Order& order, const std::vector<Object>& objects, Trace& map) {
    unsigned next = 0;
    for (unsigned index : order) {
        const auto& obj = objects[index];
        next = (next + obj.align - 1) & ~(obj.align - 1);
        std::iota(map.begin() + obj.start, map.begin() + obj.start + obj.size, next);
        next += obj.size;
    }
    return next;
}

static uint64_t misses(const Trace& lines, const Trace& map) {
    struct Pair { unsigned recent = UINT32_MAX, older = UINT32_MAX; };
    std::array<Pair, 512> sets{};
    uint64_t count = 0;
    for (unsigned ref : lines) {
        unsigned tag = map[ref];
        Pair& set = sets[tag & 511];
        if (set.recent != tag) {
            count += set.older != tag;
            set.older = set.recent;
            set.recent = tag;
        }
    }
    return count;
}

int main(int argc, char **argv) {
    unsigned seed = 960;
    if (argc > 2) return 1;
    if (argc == 2) {
        const auto *end = argv[1] + std::strlen(argv[1]);
        auto read = std::from_chars(argv[1], end, seed);
        if (read.ec != std::errc{} || read.ptr != end) return 1;
    }
    unsigned n, rounds;
    if (scanf("%u%u", &n, &rounds) != 2 || n < 3 || n > 4096) return 1;
    std::vector<Object> objects(n);
    unsigned end = 0;
    for (auto& obj : objects) {
        if (scanf("%u%u%u", &obj.start, &obj.size, &obj.align) != 3 ||
            !obj.align || (obj.align & (obj.align - 1)) || obj.align > 65536 ||
            obj.start != ((end + obj.align - 1) & ~(obj.align - 1)) ||
            !obj.size || uint64_t(obj.start) + obj.size > (1u << 24)) return 2;
        end = obj.start + obj.size;
    }
    if (getchar() != '\n') return 3;
    Trace map(end, UINT32_MAX), lines;
    Order best(n);
    std::iota(best.begin(), best.end(), 0);
    place(best, objects, map);
    uint32_t buf[4096];
    while (auto len = fread(buf, 1, sizeof(buf), stdin)) {
        if (len % 4) return 4;
        for (size_t j=0; j<len/4; ++j) {
            if (buf[j] >= end || map[buf[j]] == UINT32_MAX) return 5;
            lines.push_back(buf[j]);
        }
    }
    if (lines.empty() || ferror(stdin)) return 6;
    Score original{misses(lines,map), end}, score = original;
    std::mt19937 rng(seed);
    for (unsigned i=0; i<rounds; ++i) {
        Order trial = best;
        // Local insertions and swaps with occasional larger perturbations.
        unsigned changes = i % 8 ? 1 : 3;
        for (unsigned j=0; j<changes; ++j) {
            unsigned a = 1 + rng()%(n-1), b = 1 + rng()%(n-1);
            if (rng() & 1) std::swap(trial[a],trial[b]);
            else {
                auto k = trial[a];
                trial.erase(trial.begin()+a);
                trial.insert(trial.begin()+b,k);
            }
        }
        if (trial == best) continue;
        unsigned span = place(trial,objects,map);
        if (span > end) continue;
        Score candidate{misses(lines,map), span};
        if (candidate < score) {
            score = candidate;
            best = trial;
        }
    }
    printf("%llu %llu %u\n", (unsigned long long)original.first, (unsigned long long)score.first, score.second);
    for (unsigned index : best) printf("%u\n",index);
}
