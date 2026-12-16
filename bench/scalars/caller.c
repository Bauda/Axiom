/* Timed ax_eval calls on predecoded input. The public driver handles process tests. */
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

extern int32_t ax_eval(const int64_t *inputs, int64_t *result);
#ifdef PROFILE
void configure(void);
void begin_probe(void);
void end_probe(void);
void report_probe(void);
#endif

typedef struct {
    int64_t input[2];
    int64_t answer;
    int32_t status;
} Row;

static uint64_t ticks(void) {
    struct timespec stamp;
    if (clock_gettime(CLOCK_MONOTONIC_RAW, &stamp)) exit(2);
    return UINT64_C(1000000000) * stamp.tv_sec + stamp.tv_nsec;
}

static size_t number(const char *text, size_t maximum) {
    char *end;
    errno = 0;
    unsigned long n = strtoul(text, &end, 10);
    if (errno || *end || !n || n > maximum) exit(3);
    return (size_t)n;
}

/* Data files are generated decimal pairs. Accept no unterminated record. */
static int64_t field(int separator) {
    char token[24];
    unsigned n = 0;
    int c;
    while ((c = getchar()) != separator) {
        if (c < '0' || c > '9' || n >= 10) exit(4);
        token[n++] = (char)c;
    }
    if (!n) exit(4);
    token[n] = 0;
    return (int64_t)strtoull(token, NULL, 10);
}

static uint64_t kernel(Row *v, size_t n, size_t repeats) {
    uint64_t sum = 0;
    for (size_t r = 0; r < repeats; ++r) {
        for (size_t i = 0; i < n; ++i) {
            v[i].answer = 0;
            v[i].status = ax_eval(v[i].input, &v[i].answer);
            sum += (uint64_t)v[i].answer + (uint32_t)v[i].status;
        }
    }
    return sum;
}

int main(int argc, char **argv) {
    if (argc != 5 || strcmp(argv[1], "kernel")) return 2;
    const size_t n = number(argv[2], 65536), repeats = number(argv[3], 1048576);
    (void)number(argv[4], 24 * 65536);
    Row *rows = malloc(n * sizeof(*rows));
    if (!rows) return 3;
    for (size_t i = 0; i < n; ++i) {
        rows[i].input[0] = field(' ');
        rows[i].input[1] = field('\n');
    }
    if (getchar() != EOF || ferror(stdin)) return 4;
    uint64_t one = kernel(rows, n, 1);
#ifdef PROFILE
    configure();
    begin_probe();
#endif
    uint64_t start = ticks();
    uint64_t result = kernel(rows, n, repeats);
    uint64_t elapsed = ticks() - start;
#ifdef PROFILE
    end_probe();
#endif
    if (result != one * repeats) return 5;
    for (size_t i = 0; i < n; ++i) {
        if (rows[i].status) printf("!%" PRId32 "\n", rows[i].status);
        else printf("%" PRId64 "\n", rows[i].answer);
    }
    free(rows);
    if (fflush(stdout) || ferror(stdout)) return 6;
    fprintf(stderr, "%" PRIu64 "\n", elapsed);
#ifdef PROFILE
    report_probe();
#endif
    return 0;
}
