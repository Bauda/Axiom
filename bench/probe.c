/* Trusted test fixture for frames containing every byte, including LF. */
#ifndef _WIN32
#define _GNU_SOURCE
#include <sys/mman.h>
#include <unistd.h>
#else
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#endif
#include <stdint.h>
#include <string.h>
#include <stdio.h>
#ifdef _WIN32
#include <io.h>
#include <fcntl.h>
#endif
extern uint32_t ax_frame(uint32_t *, const uint8_t *, uint32_t, uint32_t *);
int main(void) {
#ifdef _WIN32
    if (_setmode(0, _O_BINARY) < 0 || _setmode(1, _O_BINARY) < 0) return 4;
#endif
    /* Every declared slice ends just before an inaccessible page. */
#ifdef _WIN32
    SYSTEM_INFO info;
    GetSystemInfo(&info);
    const size_t page = info.dwPageSize;
    if (page < 4096) return 5;
    uint8_t *base = VirtualAlloc(NULL, 2 * page, MEM_RESERVE | MEM_COMMIT, PAGE_READWRITE);
    DWORD previous;
    if (!base || !VirtualProtect(base + page, page, PAGE_NOACCESS, &previous)) return 5;
#else
    long bytes = sysconf(_SC_PAGESIZE);
    if (bytes < 4096) return 5;
    const size_t page = (size_t)bytes;
    uint8_t *base = mmap(NULL, 2 * page, PROT_READ | PROT_WRITE,
                         MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (base == MAP_FAILED || mprotect(base + page, page, PROT_NONE)) return 5;
#endif
    uint32_t dummy = 0;
    for (;;) {
        int n = getc(stdin);
        if (n == EOF) break;
#ifdef AX_LONG
        int high = getc(stdin);
        if (high == EOF) return 4;
        n += high * 256;
#endif
        if (n > 4092) return 4;
        uint8_t *frame = base + page - (4u + (unsigned)n);
        memcpy(frame, "1\t7\t", 4);
        if (fread(frame + 4, 1, (size_t)n, stdin) != (size_t)n) return 4;
        uint32_t row[5] = {0,0,0,0,0};
        row[0] = ax_frame(&dummy, frame, 4 + (uint32_t)n, row + 1);
        if (fwrite(row, sizeof(uint32_t), 5, stdout) != 5) return 4;
    }
#ifdef _WIN32
    if (!VirtualFree(base, 0, MEM_RELEASE)) return 5;
#else
    if (munmap(base, 2 * page)) return 5;
#endif
    return ferror(stdin) || fflush(stdout) ? 4 : 0;
}
