/* Independent judge entry. Each input is an event followed by a fresh row.
   The parent supplies admitted uint32 values only. Linking a target with more
   than one row or any text metadata is a harness error. */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>

extern uint32_t ax_step(uint32_t *state, const uint32_t *event, uint32_t *out);

int main(void) {
    uint32_t event[INPUTS], state[CELLS], out[2];
    for (;;) {
        int ok = scanf("%" SCNu32, &event[0]);
        if (ok == EOF && !ferror(stdin)) return 0;
        if (ok != 1) return 2;
        for (size_t i = 1; i < INPUTS; ++i)
            if (scanf("%" SCNu32, event + i) != 1) return 2;
        for (size_t i = 0; i < CELLS; ++i)
            if (scanf("%" SCNu32, state + i) != 1) return 2;
        if (ax_step(state, event, out) != 0) return 3;
        printf("%" PRIu32 " %" PRIu32, out[0], out[1]);
        for (size_t i = 0; i < CELLS; ++i) printf(" %" PRIu32, state[i]);
        if (putchar('\n') == EOF) return 4;
    }
}
