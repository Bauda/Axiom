/* Library helpers on disjoint, caller-owned word spans. Generated code owns all formulas. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

enum { AX_BAD = 2, AX_SPACE = 18, AX_KEY = 19, AX_MEMORY = 20, AX_IO = 21 };

#if defined(AX_SORT)
/* At most four probes per integer. Never write items until every key fits.
   Counts and indices refer to exact u32 values, not just their hash slots. */
typedef struct { uint32_t value, count; } frequency;

static int few_words(uint32_t *items, uint64_t n, uint32_t mask) {
    enum { SLOTS = 512, LIMIT = 128 };
    uint16_t index[SLOTS] = {0};
    frequency keys[LIMIT];
    unsigned used = 0;
    for (uint64_t i = 0; i < n; ++i) {
        uint32_t value = items[i];
        unsigned slot = (value * 0x9e3779b1u) >> 23;
        unsigned distance = 0;
        for (;;) {
            unsigned location = index[slot];
            if (location == 0) {
                if (used == LIMIT) return 0;
                keys[used].value = value;
                keys[used].count = 1;
                index[slot] = (uint16_t)++used;
                break;
            }
            frequency *key = keys + (location - 1);
            if (key->value == value) {
                ++key->count;
                break;
            }
            if (++distance == 4) return 0;
            slot = (slot + 1) & (SLOTS - 1);
        }
    }
    for (unsigned i = 1; i < used; ++i) {
        frequency key = keys[i];
        unsigned j = i;
        while (j > 0 && (keys[j-1].value ^ mask) > (key.value ^ mask)) {
            keys[j] = keys[j-1];
            --j;
        }
        keys[j] = key;
    }
    uint64_t pos = 0;
    for (unsigned i = 0; i < used; ++i) {
        if (keys[i].count > n - pos) return -1;
        uint64_t next = pos + keys[i].count;
        while (pos < next) items[pos++] = keys[i].value;
    }
    return pos == n ? 1 : -1;
}

/* Four stable passes. Each histogram describes the same multiset after permutation. */
uint32_t ax_radix(uint32_t *items, uint32_t *temp, uint64_t n, uint32_t descending) {
    if (n > 1048576u || descending > 1u) return AX_BAD;
    if (n < 2) return 0;
    const uint32_t mask = descending ? UINT32_MAX : 0u;
    if (n >= 256) {
        int result = few_words(items,n,mask);
        if (result != 0) return result > 0 ? 0u : AX_SPACE;
    }
    uint32_t offsets[4][256] = {{0}};
    for (uint64_t i = 0; i < n; ++i) {
        uint32_t x = items[i] ^ mask;
        ++offsets[0][x & 255u];
        ++offsets[1][(x >> 8) & 255u];
        ++offsets[2][(x >> 16) & 255u];
        ++offsets[3][x >> 24];
    }
    for (unsigned k = 0; k < 4; ++k) {
        uint32_t sum = 0;
        for (unsigned j = 0; j < 256; ++j) {
            uint32_t count = offsets[k][j];
            offsets[k][j] = sum;
            sum += count;
        }
        if (sum != n) return AX_BAD;
    }
#define AX_SCATTER(K, IN, OUT) do {                                      \
        for (uint64_t i = 0; i < n; ++i) {                               \
            uint32_t x = (IN)[i];                                        \
            unsigned digit = ((x ^ mask) >> (8u * (K))) & 255u;         \
            uint32_t to = offsets[K][digit]++;                           \
            if (to >= n) return AX_SPACE;                                \
            (OUT)[to] = x;                                               \
        }                                                                \
    } while (0)
    AX_SCATTER(0, items, temp);
    AX_SCATTER(1, temp, items);
    AX_SCATTER(2, items, temp);
    AX_SCATTER(3, temp, items);
#undef AX_SCATTER
    return 0;
}
#endif

#if defined(AX_GROUP)
#ifndef AX_CALLOC
#define AX_CALLOC calloc
#endif

/* Replace each validated key by its stable destination. The ith member of
   bucket k goes to the first slot of k plus i. Each slot is visited once. */
uint32_t ax_ranks(uint32_t *keys, uint64_t n, uint32_t groups) {
    if (groups == 0 || groups > 65536u || n > 1048576u) return AX_BAD;
    if (n == 0) return 0;
    uint32_t *next = (uint32_t *)AX_CALLOC(groups,sizeof(uint32_t));
    if (next == NULL) return AX_MEMORY;
    for (uint64_t i = 0; i < n; ++i) {
        if (keys[i] >= groups) { free(next); return AX_KEY; }
        ++next[keys[i]];
    }
    uint32_t sum = 0;
    for (uint32_t k = 0; k < groups; ++k) {
        uint32_t total = next[k];
        next[k] = sum;
        sum += total;
    }
    if (sum != n) { free(next); return AX_BAD; }
    for (uint64_t i = 0; i < n; ++i) {
        uint32_t at = next[keys[i]]++;
        if (at >= n) { free(next); return AX_SPACE; }
        keys[i] = at;
    }
    free(next);
    return 0;
}

typedef struct {
    uint32_t *data;
    uint32_t len, cap;
} bucket;

#ifndef AX_REALLOC
#define AX_REALLOC realloc
#endif

/* At most 4 * groups + 2 * n allocated words, plus one old buffer during a grow. */
uint32_t ax_groups(uint32_t *items, uint32_t *keys, uint64_t n, uint32_t groups) {
    if (groups == 0 || groups > 65536u || n > 1048576u) return AX_BAD;
    if (n == 0) return 0;
    bucket *b = (bucket *)AX_CALLOC(groups, sizeof(bucket));
    if (b == NULL) return AX_MEMORY;
    uint32_t status = 0;
    uint64_t start = 0;
    for (uint64_t i = 0; i < n; ++i) {
        uint32_t key = keys[i];
        if (key >= groups) {
            status = AX_KEY;
            goto cleanup;
        }
        bucket *v = b + key;
        if (v->len == v->cap) {
            /* A full bucket before an append contains strictly fewer than n elements. */
            uint32_t cap = v->cap == 0 ? 4u : v->cap * 2u;
            uint32_t *p = (uint32_t *)AX_REALLOC(v->data, cap * sizeof(uint32_t));
            if (p == NULL) {
                status = AX_MEMORY;
                goto cleanup;
            }
            v->data = p;
            v->cap = cap;
        }
        v->data[v->len++] = items[i];
    }
    for (uint32_t j = 0; j < groups; ++j) {
        if (b[j].len == 0) continue;
        if (b[j].len > n - start) {
            status = AX_SPACE;
            goto cleanup;
        }
        memcpy(items + start, b[j].data, b[j].len * sizeof(uint32_t));
        start += b[j].len;
    }
    if (start != n) status = AX_BAD;
cleanup:
    for (uint32_t j = 0; j < groups; ++j) free(b[j].data);
    free(b);
    return status;
}
#endif

#ifndef AX_NO_DRIVER
#if AX_LIMIT < 1 || AX_LIMIT > 1048576 || AX_INPUT < 1 || AX_INPUT > 4 || AX_OUTPUT < 1 || AX_OUTPUT > 4
#error inconsistent batch bound
#endif
#if (AX_PLANES != 0 && AX_PLANES != 2) || (AX_REDUCE != 0 && AX_REDUCE != 1)
#error inconsistent batch layout
#endif

extern uint32_t ax_batch(const uint8_t *, uint64_t, uint8_t *, uint64_t,
                         uint32_t *, uint64_t, uint64_t *);

int main(int argc, char **argv) {
    if (argc != 2 || strcmp(argv[1], "--stdio") != 0) return 64;
#ifdef _WIN32
    if (_setmode(0, _O_BINARY) < 0 || _setmode(1, _O_BINARY) < 0) return AX_IO;
#endif
    const size_t max_bytes = AX_LIMIT * AX_INPUT;
    uint8_t *input = (uint8_t *)malloc(max_bytes + 1);
    if (input == NULL) return AX_MEMORY;
    size_t bytes = fread(input, 1, max_bytes + 1, stdin);
    if (ferror(stdin) || bytes > max_bytes || bytes % AX_INPUT != 0) {
        free(input);
        return ferror(stdin) ? AX_IO : AX_BAD;
    }
    size_t count = bytes / AX_INPUT;
    size_t cap = (AX_REDUCE ? 1 : count) * AX_OUTPUT;
    size_t words = count * AX_PLANES;
    uint8_t *output = (uint8_t *)malloc(cap ? cap : 1);
    uint32_t empty = 0;
    uint32_t *temp = words ? (uint32_t *)malloc(words * sizeof(uint32_t)) : &empty;
    uint32_t status = AX_MEMORY;
    if (temp != NULL && output != NULL) {
        uint64_t written = 0;
        status = ax_batch(input, bytes, output, cap, temp, words, &written);
        if (status == 0 && written > cap) status = AX_SPACE;
        if (status == 0 && (fwrite(output, 1, (size_t)written, stdout) != written ||
                            fflush(stdout) != 0)) status = AX_IO;
    }
    if (words) free(temp);
    free(output);
    free(input);
    return (int)status;
}
#endif
