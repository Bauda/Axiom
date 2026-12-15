# Expression edits 1

Use `axc put FILE MODE EXPRESSION --json` to replace only the body. The command returns a complete source projection, status and identity. It never writes the file. The base signature and both contracts are immutable. There are three input modes.

- `--prefix` takes [core syntax](scalars.md). It can produce an incomplete draft.
- `--infix` takes a familiar expression. It has the same machine checks, truncating division and remainder as the prefix core. This operation only type-checks.
- `--math` requests mathematical integer semantics, including floor division and its corresponding remainder. The compiler tries signed 64-bit intermediates, guards the result conversion, proves the translation agrees with the expression, then proves the original contract independently. Both proofs are mandatory. Unsupported ranges, different rounding and unresolved obligations reject the edit. The expression is an explicit statement of intent. This mode does not change arithmetic on existing code.

Both familiar modes accept one ASCII expression with an optional leading `return`. Use Python precedence, integer and boolean literals, names in scope, `+ - * // %`, comparisons including chains, boolean `and or not`, `A if C else B`, `min` or `max` with at least two arguments, and unary `abs`. Unary minus is limited to literals. Booleans do not coerce to integers. No dynamic names, arbitrary calls, imports or attribute access. Core typing and expansion limits apply. The parser reads at most 4,096 characters and 256 Python syntax nodes. No candidate string is evaluated as Python.

If signed truncation makes the direct translation disagree, the compiler may retry with an explicit quotient and remainder correction. For opposite signs and nonzero remainder, subtract one from the truncating quotient and add the divisor to the truncating remainder. The evidence includes failed prior obligations. Both the corrected expression and the original contract must still verify. A zero divisor or overflowing quotient is never permitted.

`axc grammar FILE --json` emits GBNF for a depth-five subset of prefix bodies with at most one machine integer type plus booleans. It includes valid in-scope names, range-bounded literals, arithmetic, comparisons, logic and lazy conditionals. It excludes holes and conversions. Regenerate after a signature change. A complete grammar-conforming edit still requires semantic verification.
