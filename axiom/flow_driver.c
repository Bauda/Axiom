/* Exclusive state and framed stdio. The generated object decodes and evaluates records. */
#include <errno.h>
#include <stdint.h>
#include <string.h>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#define ax_read _read
#define ax_write _write
typedef int count_t;
#else
#include <unistd.h>
#define ax_read read
#define ax_write write
typedef ssize_t count_t;
#endif

#if AX_OUTPUTS < 1 || AX_OUTPUTS > 8 || AX_STATE < 1 || AX_STATE > 1048576 || AX_FRAME != 4096
#error inconsistent frame layout
#endif
enum { BLOCK = 65536, REPLY = AX_OUTPUTS * 11 + 16 };
#ifdef AX_OWNED
extern uint32_t ax_owned_frame(const uint8_t *, uint32_t, uint32_t *);
#define AX_FRAME_CALL(data, length, output) ax_owned_frame((data), (length), (output))
#else
extern uint32_t ax_frame(uint32_t *, const uint8_t *, uint32_t, uint32_t *);
#define AX_FRAME_CALL(data, length, output) ax_frame(state, (data), (length), (output))
#endif

static int send_all(const uint8_t *p, unsigned n) {
    while (n > 0) {
        count_t k = ax_write(1, p, n);
        if (k < 0 && errno == EINTR) continue;
        if (k <= 0 || (unsigned)k > n) return 0;
        p += (unsigned)k;
        n -= (unsigned)k;
    }
    return 1;
}

static unsigned answer(uint8_t *dst, uint32_t status, const uint32_t *values) {
    static const char *const errors[] = {
        "!frame\n", "!schema\n", "!type\n", "!text\n",
        "!requires\n", "!bounds\n", "!invariant\n", "!ensures\n"
    };
    if (status != 0) {
        const char *s = status >= 10 && status <= 17 ? errors[status - 10] : "!internal\n";
        unsigned n = (unsigned)strlen(s);
        memcpy(dst, s, n);
        return n;
    }
    unsigned n = 0;
    for (unsigned i = 0; i < AX_OUTPUTS; ++i) {
        uint8_t digits[10];
        unsigned d = 0;
        uint32_t x = values[i];
        do {
            digits[d++] = (uint8_t)('0' + x % 10);
            x /= 10;
        } while (x);
        while (d) dst[n++] = digits[--d];
        dst[n++] = i + 1 == AX_OUTPUTS ? '\n' : '\t';
    }
    return n;
}

int main(int argc, char **argv) {
    if (argc != 2 || strcmp(argv[1], "--stdio")) return 2;
#ifdef _WIN32
    if (_setmode(0, _O_BINARY) < 0 || _setmode(1, _O_BINARY) < 0) return 4;
#endif
    /* Fixed storage, exclusively owned by this invocation, shared with no other thread. */
#ifndef AX_OWNED
    static uint32_t state[AX_STATE];
#endif
    uint32_t values[AX_OUTPUTS];
    uint8_t input[BLOCK], output[BLOCK], fragment[AX_FRAME];
    unsigned carry = 0;
    int too_long = 0;
    for (;;) {
        count_t got = ax_read(0, input, BLOCK);
        if (got < 0 && errno == EINTR) continue;
        if (got < 0) return 4;
        if (!got) {
            if ((too_long || carry) && !send_all((const uint8_t *)"!frame\n", 7)) return 4;
            return 0;
        }
        unsigned used = 0, cursor = 0;
        while (cursor < (unsigned)got) {
            const uint8_t *start = input + cursor;
            const uint8_t *nl = (const uint8_t *)memchr(start, '\n', (unsigned)got - cursor);
            unsigned size = nl ? (unsigned)(nl - start) : (unsigned)got - cursor;
            if (size > AX_FRAME - carry) too_long = 1;
            if (!too_long && (carry || !nl)) {
                memcpy(fragment + carry, start, size);
                carry += size;
            }
            if (!nl) break;
            uint32_t rc = too_long ? 10 : AX_FRAME_CALL(carry ? fragment : start,
                                                    carry ? carry : size, values);
            if (BLOCK - used < REPLY) {
                if (!send_all(output, used)) return 4;
                used = 0;
            }
            used += answer(output + used, rc, values);
            if (rc && (rc < 10 || rc >= 16)) {
                if (!send_all(output, used)) return 4;
                return 5;
            }
            carry = 0;
            too_long = 0;
            cursor += size + 1;
        }
        if (!send_all(output, used)) return 4;
    }
}
