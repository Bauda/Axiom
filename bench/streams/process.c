/* Measure a fresh program after a small exec boundary, including the final write.
   The high-water mark should not include a test generator's Python heap. */
#define _GNU_SOURCE
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static uint64_t ns(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC_RAW, &t)) exit(2);
    return (uint64_t)t.tv_sec * UINT64_C(1000000000) + (uint64_t)t.tv_nsec;
}

static long micros(struct timeval v) {
    return v.tv_sec * 1000000L + v.tv_usec;
}

int main(int argc, char **argv) {
    if (argc != 2) return 2;
    struct rusage usage = {0};
    int status;
    uint64_t start = ns();
    pid_t pid = fork();
    if (pid < 0) return 3;
    if (pid == 0) {
#ifdef AX_SCALAR
        execl(argv[1], argv[1], "--batch", (char *)NULL);
#else
        execl(argv[1], argv[1], "--stdio", (char *)NULL);
#endif
        _exit(127);
    }
    if (wait4(pid, &status, 0, &usage) != pid) return 4;
    uint64_t elapsed = ns() - start;
    if (!WIFEXITED(status) || WEXITSTATUS(status)) return 5;
    fprintf(stderr, "%" PRIu64 " %ld %ld %ld %ld %ld %ld %ld\n",
            elapsed, usage.ru_maxrss, micros(usage.ru_utime), micros(usage.ru_stime),
            usage.ru_minflt, usage.ru_majflt, usage.ru_nvcsw, usage.ru_nivcsw);
    return 0;
}
