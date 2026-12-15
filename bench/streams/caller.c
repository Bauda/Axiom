/* Time one stream of independent calls on an owned store. No JIT or LTO.
   Each process receives the same little-endian fixture via stdin. */
#define _POSIX_C_SOURCE 200809L
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#ifdef AX_OWNED
extern uint32_t ax_owned_frame(const uint8_t *, uint32_t, uint32_t *);
extern uint32_t ax_owned_step(const uint32_t *, uint32_t *);
extern void ax_owned_copy(uint32_t *);
extern void ax_owned_reset(void);
#define AX_STEP(event, out) ax_owned_step((event), (out))
#define AX_FRAME_CALL(data, length, out) ax_owned_frame((data), (length), (out))
#else
extern uint32_t ax_frame(uint32_t *, const uint8_t *, uint32_t, uint32_t *);
extern uint32_t ax_step(uint32_t *, const uint32_t *, uint32_t *);
#define AX_STEP(event, out) ax_step(state, (event), (out))
#define AX_FRAME_CALL(data, length, out) ax_frame(state, (data), (length), (out))
#endif

typedef uint32_t Event[AX_INPUTS];
typedef uint32_t Record[1 + AX_OUTPUTS];
typedef struct {
    const uint8_t *start;
    uint32_t size;
} Slice;

static uint32_t state[AX_STATE];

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
    if (argc != 5) return 2;
    const int frames = !strcmp(argv[1], "frame");
    if (!frames && strcmp(argv[1], "step")) return 2;
    const size_t n = number(argv[2], 1048576);
    const size_t repeats = number(argv[3], 1048576);
    const size_t bytes = number(argv[4], 268435456);
    Record *out = calloc(n, sizeof(Record));
    /* malloc gives step inputs the required u32 alignment. */
    void *raw = malloc(bytes);
    if (!out || !raw || fread(raw, 1, bytes, stdin) != bytes || getc(stdin) != EOF || ferror(stdin)) return 4;
    Slice *parts = NULL;
    if (frames) {
        size_t cursor = 0;
        parts = calloc(n, sizeof(Slice));
        if (!parts) return 5;
        for (size_t i = 0; i < n; ++i) {
            uint32_t len;
            if (bytes - cursor < sizeof len) return 6;
            memcpy(&len, (const uint8_t *)raw + cursor, sizeof len);
            cursor += sizeof len;
            if (len > bytes - cursor || len > AX_FRAME) return 6;
            parts[i] = (Slice){(const uint8_t *)raw + cursor, len};
            cursor += len;
        }
        if (cursor != bytes) return 6;
    } else if (bytes != n * sizeof(Event)) {
        return 6;
    }

#ifdef PROFILE
    configure();
#endif
    uint64_t duration = 0;
    for (size_t pass = 0; pass <= repeats; ++pass) {
#ifdef AX_OWNED
        ax_owned_reset();
#else
        memset(state, 0, sizeof state);
#endif
        uint64_t begin = ns();
#ifdef PROFILE
        if (pass) begin_probe();
#endif
        if (frames) {
            for (size_t i = 0; i < n; ++i) {
                out[i][0] = AX_FRAME_CALL(parts[i].start, parts[i].size, out[i] + 1);
            }
        } else {
            const Event *events = raw;
            for (size_t i = 0; i < n; ++i) {
                out[i][0] = AX_STEP(events[i], out[i] + 1);
            }
        }
#ifdef PROFILE
        if (pass) end_probe();
#endif
        uint64_t end = ns();
        if (pass) duration += end - begin;
    }
    /* The parent checks every reply and every state word outside the timed region. */
#ifdef AX_OWNED
    ax_owned_copy(state);
#endif
    if (fwrite(out, sizeof(Record), n, stdout) != n ||
        fwrite(state, sizeof state, 1, stdout) != 1 || fflush(stdout)) return 7;
    free(parts);
    free(raw);
    free(out);
    fprintf(stderr, "%" PRIu64 "\n", duration);
#ifdef PROFILE
    report_probe();
#endif
    return 0;
}
