/* Independent caller for either compiler. Each timed call crosses the same ABI. */
#define _POSIX_C_SOURCE 200809L
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <time.h>

typedef struct {
    int64_t args[2], expected, status;
} Case;
_Static_assert(sizeof(Case)==32, "unexpected layout");

extern int32_t ax_eval(const int64_t *args, int64_t *out);

static uint64_t ticks(void) {
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC, &ts)) abort();
    return (uint64_t)ts.tv_sec * 1000000000U + (uint64_t)ts.tv_nsec;
}

static long high_water(void) {
    FILE *f = fopen("/proc/self/status", "r");
    long n = -1;
    char line[256];
    if (!f) return -1;
    while (fgets(line, sizeof line, f))
        if (sscanf(line, "VmHWM: %ld", &n) == 1) break;
    fclose(f);
    return n;
}

static uint64_t kernel(const Case *cases, size_t count, size_t reps) {
    uint64_t sum = 0;
    for (size_t j = 0; j < reps; ++j) {
        for (size_t i = 0; i < count; ++i) {
            int64_t out = 0;
            int32_t status = ax_eval(cases[i].args, &out);
            sum += (uint64_t)out + (uint32_t)status;
        }
    }
    return sum;
}

int main(int argc, char **argv) {
    if (argc != 4) return 2;
    size_t n = strtoul(argv[2], NULL, 10), reps = strtoul(argv[3], NULL, 10);
    if (!n || !reps || n > (1U<<21) || reps > (1U<<20)) return 2;
    Case *v = malloc(n * sizeof(Case));
    FILE *f = fopen(argv[1], "rb");
    if (!v || !f || fread(v, sizeof(Case), n, f) != n || fgetc(f) != EOF) return 3;
    fclose(f);
    uint64_t expected = 0;
    for (size_t i=0; i<n; ++i) {
        int64_t out = 0;
        int32_t code = ax_eval(v[i].args, &out);
        if (code != v[i].status || out != v[i].expected) return 4;
        expected += (uint64_t)out + (uint32_t)code;
    }
    size_t warm = reps/8+1;
    if (kernel(v,n,warm) != expected*warm) return 5;
    uint64_t before=ticks();
    uint64_t checksum=kernel(v,n,reps);
    uint64_t after=ticks();
    if (checksum != expected*reps) return 6;
    printf("%" PRIu64 " %ld %" PRIu64 "\n", after-before, high_water(), checksum);
    free(v);
    return 0;
}
