/* Trusted test fixture for frames containing every byte, including LF. */
#include <stdint.h>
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
    uint8_t frame[4 + 255] = {'1','\t','7','\t'};
    uint32_t dummy = 0;
    for (;;) {
        int n = getc(stdin);
        if (n == EOF) break;
        if (fread(frame + 4, 1, (size_t)n, stdin) != (size_t)n) return 4;
        uint32_t row[5] = {0,0,0,0,0};
        row[0] = ax_frame(&dummy, frame, 4 + (uint32_t)n, row + 1);
        if (fwrite(row, sizeof(uint32_t), 5, stdout) != 5) return 4;
    }
    return ferror(stdin) || fflush(stdout) ? 4 : 0;
}
