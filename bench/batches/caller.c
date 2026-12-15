/* Release kernels called through the same ABI on the same buffers. */
#define _POSIX_C_SOURCE 200809L
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

extern uint32_t ax_batch(const uint8_t *, uint64_t, uint8_t *, uint64_t,
                         uint32_t *, uint64_t, uint64_t *);
#ifdef PROFILE
void configure(void);
void begin_probe(void);
void end_probe(void);
void report_probe(void);
#endif

static uint64_t ns(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC_RAW, &t)) exit(2);
    return (uint64_t)t.tv_sec * UINT64_C(1000000000) + (uint64_t)t.tv_nsec;
}

static size_t number(const char *s, size_t max) {
    char *end;
    unsigned long n = strtoul(s, &end, 10);
    if (*end || n == 0 || n > max) exit(3);
    return (size_t)n;
}

int main(int argc, char **argv) {
    if (argc != 5 || strcmp(argv[1], "kernel")) return 2;
    const size_t n = number(argv[2], AX_LIMIT);
    const size_t repeats = number(argv[3], 1048576);
    const size_t bytes = number(argv[4], AX_INPUT * AX_LIMIT);
    if (bytes != n * AX_INPUT) return 3;
    size_t size = (AX_REDUCE ? 1 : n) * AX_OUTPUT;
    size_t words = n * AX_PLANES;
    uint8_t *input = malloc(bytes), *output = malloc(size);
    uint32_t empty = 0;
    uint32_t *temp = words ? malloc(words * sizeof(uint32_t)) : &empty;
    if (!input || !output || !temp) return 4;
    if (fread(input, 1, bytes, stdin)!=bytes || fgetc(stdin)!=EOF || ferror(stdin)) return 5;
    uint64_t written = 0;
    if (ax_batch(input,bytes,output,size,temp,words,&written) || written > size) return 6;
#ifdef PROFILE
    configure();
    begin_probe();
#endif
    uint64_t start = ns();
    for (size_t i = 0; i < repeats; ++i) {
        if (ax_batch(input,bytes,output,size,temp,words,&written)) return 6;
    }
    uint64_t elapsed = ns() - start;
#ifdef PROFILE
    end_probe();
#endif
    if (written > size || fwrite(output,1,written,stdout)!=written || fflush(stdout)) return 7;
    free(input);
    free(output);
    if (words) free(temp);
    fprintf(stderr, "%" PRIu64 "\n", elapsed);
#ifdef PROFILE
    report_probe();
#endif
    return 0;
}
