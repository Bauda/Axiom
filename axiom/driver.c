/* Axiom scalar driver v1. The linked object owns all program semantics. */
#include <errno.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern int32_t ax_eval(const int64_t *inputs, int64_t *result);

static int read_value(const char *s, unsigned index, int64_t *v) {
    if ((AX_BOOLS >> index) & 1U) {
        if (!strcmp(s, "true")) { *v = 1; return 1; }
        if (!strcmp(s, "false")) { *v = 0; return 1; }
        return 0;
    }
    const char *digits = s + (*s == '-');
    if (*digits == '0' && (digits != s || digits[1])) return 0;
    if (*digits < '0' || *digits > '9') return 0;
    char *end = NULL;
    errno = 0;
    intmax_t n = strtoimax(s, &end, 10);
    if (errno || *end || n < INT64_MIN || n > INT64_MAX) return 0;
    *v = (int64_t)n;
    return 1;
}

static int evaluate(int n, char **args) {
    int64_t values[32] = {0}, out = 0;
    if (n != AX_N) return 2;
    for (int i = 0; i < n; ++i)
        if (!read_value(args[i], (unsigned)i, &values[i])) return 2;
    int rc = ax_eval(values, &out);
    if (rc) return rc;
    if (AX_RETBOOL) puts(out ? "true" : "false");
    else printf("%" PRId64 "\n", out);
    return 0;
}

static int line_result(char *line) {
    char *words[32];
    int count = 0;
    char *p = line;
    for (;;) {
        p += strspn(p, " \t\r");
        if (!*p) break;
        if (count == 32) return 2;
        words[count++] = p;
        p += strcspn(p, " \t\r");
        if (!*p) break;
        *p++ = '\0';
    }
    return evaluate(count, words);
}

int main(int argc, char **argv) {
    if (argc != 2 || strcmp(argv[1], "--batch")) {
        int status = evaluate(argc - 1, argv + 1);
        if (status) fprintf(stderr, "!%d\n", status);
        return status;
    }
    char line[2048];
    size_t n = 0;
    int bad = 0;
    for (;;) {
        int c = getchar();
        if (c == EOF && n == 0 && !bad) break;
        if (c == '\n' || c == EOF) {
            line[n] = 0;
            int rc = bad ? 2 : line_result(line);
            if (rc) printf("!%d\n", rc);
            n = 0;
            bad = 0;
            if (c == EOF) break;
        } else if (c == 0 || n >= sizeof(line)-1) bad = 1;
        else line[n++] = (char)c;
    }
    return ferror(stdin) || ferror(stdout) ? 6 : 0;
}
