/* One-word Cranelift values for a single pure step returning [FIELDS]i64.
   The owner supplies the arena for this call and validates the whole result. */
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

extern int64_t ENTRY(PARAMETERS);
static int64_t arena[1024];
static int64_t top;

int64_t marv_rt_alloc(int64_t length) {
    if (length <= 0 || length > 1024 - top) exit(20);
    int64_t at = top;
    top += length;
    return (int64_t)(intptr_t)&arena[at];
}
int64_t marv_rt_heap_mark(void) { return top; }
void marv_rt_heap_reset(int64_t start) {
    if (start < 0 || start > top) exit(20);
    top = start;
}
void marv_rt_bounds_fail(int64_t index, int64_t length) {
    (void)index;
    (void)length;
    exit(19);
}

int main(void) {
    int64_t args[ARITY];
    for (;;) {
        int ok = scanf("%" SCNd64, &args[0]);
        if (ok == EOF) return ferror(stdin) ? 2 : 0;
        if (ok != 1) return 2;
        for (int i = 1; i < ARITY; ++i)
            if (scanf("%" SCNd64, &args[i]) != 1) return 2;
        marv_rt_heap_reset(0);
        uintptr_t address = (uintptr_t)ENTRY(ARGUMENTS);
        uintptr_t base = (uintptr_t)&arena[0];
        if (address < base || (address-base) % sizeof(int64_t) != 0) return 18;
        size_t at = (address-base) / sizeof(int64_t);
        if (at >= (size_t)top || (size_t)top-at <= FIELDS || arena[at] != FIELDS) return 18;
        for (int i = 0; i < FIELDS; ++i) {
            int64_t value = arena[at+1+i];
            if (printf("%" PRId64 "%c", value, i==FIELDS-1 ? '\n' : ' ') < 0) return 21;
        }
    }
}
