# Scalar core 1

One UTF-8 definition per file. Whitespace separates tokens. The keywords and operator names are reserved. Names match `[a-zA-Z_][a-zA-Z_0-9]{0,62}`. No comments, strings, implicit conversions or imports. Trailing input and missing children are errors. Limits are 65,536 bytes, 32 parameters, 1,024 expression nodes and depth 64 below each root.

```text
def NAME (NAME:TYPE)* -> TYPE effects pure (pre BOOL)? (post BOOL)? body EXPR
```

Types are `u8`, `u32`, `i64` and `bool`. Decimal integers omit plus signs, separators, leading zeroes and negative zero. Boolean literals are `true` and `false`. A parameter is immutable. A draft can have explicit `?` holes in its body. The signature grants no effects. There is no executable allocation or recursion in this subset. [Closed modules](modules.md) add typed calls and bounded tail recursion around the same expressions.

Operators use prefix form. Each subtree has exactly one type. A body receives the return type. Comparisons infer a common operand type from nonliteral operands, defaulting to i64 when neither supplies a type. Arithmetic and branch result types propagate to their operands. `eq ne` compare like types. `lt le gt ge` require numbers. `not and or` take booleans. `if` takes a boolean and two equal result types.

Evaluation goes left to right. `if` evaluates only the selected branch. `and` and `or` short-circuit. `min max add sub mul div mod` require like numeric types. Machine arithmetic checks every intermediate. Division truncates toward zero. Remainder equals dividend minus quotient times divisor. Zero divisors and signed minimum divided by −1 fail for both operations. `to_u8 to_u32 to_i64` check range before conversion.

Unsigned `band bor bxor shl shr` take two operands of the same u8 or u32 type. AND, OR and XOR operate on all bits. Shifts require a count below the word width. A larger count produces `shift_range`. Right shift fills with zeros. Left shift fails with `overflow` on loss of any set bit. No implicit modulo reduction of counts.

Untrusted inputs must be in range and satisfy `pre`. Missing contracts mean true. Only `post` sees `result`. Within contracts, `int` widens a machine integer into a logical integer with mathematical floor division and the corresponding remainder. A contract can narrow a logical integer with `to_u8`, `to_u32` or `to_i64` after a range check. The logical value cannot occur in the executable body. Ordinary machine expressions retain their checks. A failed postcondition is an execution error in the interpreter.

The v1 identity is SHA-256 of UTF-8 `axiom/1/TAG`, a zero byte and compact, sorted-key, ASCII JSON. Each node is `[operation,type,literal_or_parameter_index_or_null,children]`. The interface includes ordered types, result type, effects and contracts. A definition includes its interface hash and body. Names and file paths are excluded. This identifies normalized structure only.

The CLI emits a single JSON value. Exit 0 means the requested operation completed, 2 means invalid source, usage or execution, and 4 means an I/O failure.

## Verification

`axc verify FILE [--timeout-ms N]` uses the optional Z3 dependency. It checks every safety obligation in evaluation order. The precondition itself must be defined over the entire input domain. The precondition must be satisfiable. Body and postcondition obligations assume the precondition and the branch path. Earlier obligations must already be discharged. The final condition checks the postcondition. A missing postcondition certifies only safety. Encodings use mathematical integers with explicit machine range constraints and signed quotient rules. This depends on the scalar translation and the solver. No result is reused from a cache.

For an unsigned operand, a direct logical widening of an unsigned value or a fitting nonnegative literal, the solver can retain bit-vector comparison at a common width that covers both operands. This requires known bounds for each operand. Mathematical intermediates have no such guarantee. Synthesis likewise compares candidate results as words only inside checked unsigned domains.

The default time allowance is 3,000 ms per definition. Zero requests an immediate timeout. A satisfiable negated goal must replay at the same path and with the same diagnostic in the evaluator. Paths use child indices from zero. Vacuity refutes the nonempty-domain requirement. An unresolved, refuted or unsupported obligation exits 3. Missing solver and solver errors exit 4. Inconsistent replay exits 5. All block verified publication. See [Z3 arithmetic](https://microsoft.github.io/z3guide/docs/theories/Arithmetic/) and [bit vectors](https://microsoft.github.io/z3guide/docs/theories/Bitvectors/) for the underlying theory.
