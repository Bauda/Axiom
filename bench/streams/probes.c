/* Compiled only in a separate diagnostic binary. Observe this thread's user
   operations. Failure to acquire a counter is recorded and never extrapolated. */
#define _GNU_SOURCE
#include <errno.h>
#include <inttypes.h>
#include <linux/perf_event.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/ioctl.h>
#include <sys/syscall.h>
#include <unistd.h>

static int fd = -1;
static int unavailable = 0;
static uint64_t allocations = 0;
static int recording = 0;
static uint64_t measured[3];

void *__real_malloc(size_t);
void *__real_calloc(size_t, size_t);
void *__real_realloc(void *, size_t);
void *__real_aligned_alloc(size_t, size_t);
int __real_posix_memalign(void **, size_t, size_t);

void *__wrap_malloc(size_t size) {
    allocations += recording;
    return __real_malloc(size);
}
void *__wrap_calloc(size_t count, size_t size) {
    allocations += recording;
    return __real_calloc(count, size);
}
void *__wrap_realloc(void *ptr, size_t size) {
    allocations += recording;
    return __real_realloc(ptr, size);
}
void *__wrap_aligned_alloc(size_t alignment, size_t size) {
    allocations += recording;
    return __real_aligned_alloc(alignment, size);
}
int __wrap_posix_memalign(void **p, size_t alignment, size_t size) {
    allocations += recording;
    return __real_posix_memalign(p, alignment, size);
}

void configure(void) {
    const char *name = getenv("AX_COUNTER");
    if (!name || name[0] < '0' || name[0] > '5' || name[1]) exit(8);
    struct perf_event_attr attr = {
        .type = PERF_TYPE_HARDWARE,
        .size = sizeof attr,
        .config = (unsigned)(name[0] - '0'),
        .read_format = PERF_FORMAT_TOTAL_TIME_ENABLED | PERF_FORMAT_TOTAL_TIME_RUNNING,
        .disabled = 1, .exclude_kernel = 1, .exclude_hv = 1
    };
    fd = (int)syscall(SYS_perf_event_open, &attr, 0, -1, -1, PERF_FLAG_FD_CLOEXEC);
    if (fd < 0) unavailable = errno;
}

void begin_probe(void) {
    if (fd >= 0 && ioctl(fd, PERF_EVENT_IOC_ENABLE, 0)) unavailable = errno;
    recording = 1;
}

void end_probe(void) {
    recording = 0;
    if (fd >= 0 && ioctl(fd, PERF_EVENT_IOC_DISABLE, 0)) unavailable = errno;
}

void report_probe(void) {
    if (fd >= 0) {
        if (read(fd, measured, sizeof measured) != (ssize_t)sizeof measured)
            unavailable = errno ? errno : EIO;
        close(fd);
    }
    fprintf(stderr, "%d %" PRIu64 " %" PRIu64 " %" PRIu64 " %" PRIu64 "\n",
            unavailable, measured[0], measured[1], measured[2], allocations);
}
