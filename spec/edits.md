# Expression edits 1

Use `axc put FILE MODE EXPRESSION --json` to replace only the body. The command returns a complete source projection, status and identity. It never writes the file. The base signature and both contracts are immutable. The following three modes take expressions.

- `--prefix` takes [core syntax](scalars.md). It can produce an incomplete draft.
- `--infix` takes a familiar expression. It has the same machine checks, truncating division and remainder as the prefix core. This operation only type-checks.
- `--math` requests mathematical integer semantics, including floor division and its corresponding remainder. The compiler tries signed 64-bit intermediates, guards the result conversion, proves the translation agrees with the expression, then proves the original contract independently. Both proofs are mandatory. Unsupported ranges, different rounding and unresolved obligations reject the edit. The expression is an explicit statement of intent. This mode does not change arithmetic on existing code.

The two expression modes also support `& | ^ << >>`. In checked mode both operands must have the same unsigned type. In mathematical mode each bitwise subtree operates on checked u32 words, with leaves limited to numeric parameter names or nonnegative u32 literals. The result is widened for enclosing arithmetic. A single complemented operand of bitwise AND, as in `word & ~mask`, is accepted in mathematical mode. The other u32 operand makes the high bits irrelevant. Other uses of complement are unavailable.

Both familiar modes accept one ASCII expression with an optional leading `return`. Use Python precedence, integer and boolean literals, names in scope, `+ - * // %`, comparisons including chains, boolean `and or not`, `A if C else B`, `min` or `max` with at least two arguments, and unary `abs`. Unary minus is limited to literals. Booleans do not coerce to integers. No dynamic names, arbitrary calls, imports or attribute access. Core typing and expansion limits apply. The parser reads at most 4,096 characters and 256 Python syntax nodes. No candidate string is evaluated as Python.

If signed truncation makes the direct translation disagree, the compiler may retry with an explicit quotient and remainder correction. For opposite signs and nonzero remainder, subtract one from the truncating quotient and add the divisor to the truncating remainder. The evidence includes failed prior obligations. Both the corrected expression and the original contract must still verify. A zero divisor or overflowing quotient is never permitted.

`axc grammar FILE --json` emits GBNF for a depth-five subset of prefix bodies with at most one machine integer type plus booleans. It includes valid in-scope names, range-bounded literals, arithmetic, comparisons, logic and lazy conditionals. It excludes holes and conversions. Regenerate after a signature change. A complete grammar-conforming edit still requires semantic verification.

## Function edits

`axc put FILE --function TEXT --json` accepts a complete familiar definition, a body with a return on every path or a single expression. Use a matching name and ordered parameter names. Optional annotations must be `bool` for booleans and `int` for numbers. For multiline text pass `-` for TEXT and write the edit on stdin.

`--delta` takes a complete, verified base without a parameter named `previous`. When spelling a full function add one last parameter `previous` of the return type. In the edit this name always denotes the original result. A path that falls through or returns `previous` keeps that result. Other paths specify an exact new value.

Both modes use [bounded synthesis](synthesis.md) on a temporary relation and recheck the original contract after replacing only the body. The temporary relation never changes the external signature. Expressions have the mathematical interpretation above. Local assignments, nested if/elif/else statements and returns are allowed. Arithmetic updates `+= -= *= //= %=` are available on a previously assigned local. Each assignment binds a new value on the current path. Parameters, `previous`, `abs`, `min` and `max` cannot be assigned. Even unused assignments must be defined when reached. Only the chosen branch is evaluated. Arbitrary Python execution, loops, decorators, default arguments and implicit integer-to-boolean conversions are unavailable.

Limits are 8,192 ASCII input characters, 512 syntax nodes and 192 visits to statement continuations, followed by core size limits on the expanded relation. Simplify the change if expansion exceeds these limits.

`axc grammar FILE --delta` generates a bounded Python-style subset of partial edits for u32 and boolean definitions with Python-compatible names. Each completion has one to three one-line guarded returns. Conditions and results use in-scope names and type-directed syntax. The vocabulary bounds operator counts and decimal literals. The grammar alone cannot establish definition size limits, bitwise operand restrictions, safety, agreement with requirements or the original contract.
