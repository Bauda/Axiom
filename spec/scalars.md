# Scalar core 1

One UTF-8 definition per file. Whitespace separates tokens. The keywords and operator names are reserved. Names match `[a-zA-Z_][a-zA-Z_0-9]{0,62}`. No comments, strings, implicit conversions or imports. Trailing input and missing children are errors. Limits are 65,536 bytes, 32 parameters, 1,024 expression nodes and depth 64 below each root.

```text
def NAME (NAME:TYPE)* -> TYPE effects pure (pre BOOL)? (post BOOL)? body EXPR
```

Types are `u8`, `u32`, `i64` and `bool`. Decimal integers omit plus signs, separators, leading zeroes and negative zero. Boolean literals are `true` and `false`. A parameter is immutable. A draft can have explicit `?` holes in its body. The signature grants no effects. There is no executable allocation or recursion in this subset. [Closed modules](modules.md) add typed calls and bounded tail recursion around the same expressions. [Selecting a composition](modules.md#choose-between-calls) preserves the target's scalar signature, including the input domain and output contract.

Operators use prefix form. Each subtree has exactly one type. A body receives the return type. Comparisons infer a common operand type from nonliteral operands, defaulting to i64 when neither supplies a type. Arithmetic and branch result types propagate to their operands. `eq ne` compare like types. `lt le gt ge` require numbers. `not and or` take booleans. `if` takes a boolean and two equal result types.

Evaluation goes left to right. `if` evaluates only the selected branch. `and` and `or` short-circuit. `min max add sub mul div mod` require like numeric types. Machine arithmetic checks every intermediate. Division truncates toward zero. Remainder equals dividend minus quotient times divisor. Zero divisors and signed minimum divided by −1 fail for both operations. `to_u8 to_u32 to_i64` check range before conversion.

For a nonnegative distance between two numbers use `sub max x y min x y`. All three operations have the same type. This is the [checked familiar expansion of `abs(x - y)`](edits.md#checked-magnitude-and-distance). A signed distance that exceeds the result type fails with `overflow`.

Unsigned `band bor bxor shl shr` take two operands of the same u8 or u32 type. AND, OR and XOR operate on all bits. Shifts require a count below the word width. A larger count produces `shift_range`. Right shift fills with zeros. Left shift fails with `overflow` on loss of any set bit. No implicit modulo reduction of counts.

Untrusted inputs must be in range and satisfy `pre`. Missing contracts mean true. Only `post` sees `result`. Within contracts, `int` widens a machine integer into a logical integer with mathematical floor division and the corresponding remainder. A contract can narrow a logical integer with `to_u8`, `to_u32` or `to_i64` after a range check. The logical value cannot occur in the executable body. For native builds the [entry check](native.md#mathematical-checks) requires a conservative bound fitting at most 256 signed bits. Ordinary machine expressions retain their checks. A failed postcondition is an execution error in the interpreter.

The v1 identity is SHA-256 of UTF-8 `axiom/1/TAG`, a zero byte and compact, sorted-key, ASCII JSON. Each node is `[operation,type,literal_or_parameter_index_or_null,children]`. The interface includes ordered types, result type, effects and contracts. A definition includes its interface hash and body. Names and file paths are excluded. This identifies normalized structure only.

Single-request CLI commands emit one JSON value. Streaming commands emit one per request. Exit 0 means the requested operation completed, 2 means invalid source, usage or execution, and 4 means an I/O failure.

## Verification

`axc verify FILE [--timeout-ms N]` uses the optional Z3 dependency. It checks every safety obligation in evaluation order. The precondition itself must be defined over the entire input domain. The precondition must be satisfiable. Body and postcondition obligations assume the precondition and the branch path. Earlier obligations must already be discharged. The final condition checks the postcondition. A missing postcondition certifies only safety. Encodings use mathematical integers with explicit machine range constraints and signed quotient rules. This depends on the scalar translation and the solver. No result is reused from a cache.

For an unsigned operand, a direct logical widening of an unsigned value or a fitting nonnegative literal, the solver can retain bit-vector comparison at a common width that covers both operands. This requires known bounds for each operand. A conditional whose two values each have a known unsigned bound fits the greater of the two widths. Distribute conversion over the conditional only after checking both branches. Keep each cast guard under its original activation condition. General mathematical intermediates have no such guarantee. Synthesis likewise compares candidate results as words only inside checked unsigned domains.

The default time allowance is 3,000 ms per definition. Zero requests an immediate timeout. A satisfiable negated goal must replay at the same path and with the same diagnostic in the evaluator. Paths use child indices from zero. Vacuity refutes the nonempty-domain requirement. An unresolved, refuted or unsupported obligation exits 3. Missing solver and solver errors exit 4. Inconsistent replay exits 5. All block verified publication. See [Z3 arithmetic](https://microsoft.github.io/z3guide/docs/theories/Arithmetic/) and [bit vectors](https://microsoft.github.io/z3guide/docs/theories/Bitvectors/) for the underlying theory.

### Products

A scalar body can use the following proof rule when both factors are nonconstant. Input types, simple precondition comparisons and expression structure suggest two finite integer intervals. These suggestions are untrusted. Multiply each endpoint of the first by each endpoint of the second as mathematical integers. Fixing either argument makes the product linear in the other, so the four values bound the whole rectangle, including signed and singleton intervals.

* `product_bounds` requires all endpoint products to fit. The solver must also prove that the two **actual factors** stay inside their intervals whenever the multiplication executes, under the exact domain, precondition and path. Only then is this product overflow guard established. All child guards have already been checked.
* If any endpoint product is out of range, ask whether one input reaches both coordinates of such a pair together on the active path. A witness has to replay as an overflow at this operation to support a `product_extreme` refutation. Failure to reach any of those pairs gives no proof of safety.
* `product_exact` checks the actual overflow condition when the preceding steps do not decide. A fresh mathematical integer may stand for each compound factor. The query requires each such name to equal the exact expression. Every violating input has that extension, and every satisfying extended violation projects to an actual violating input. The evaluator replays any concrete witness.

The product term used in enclosing expressions remains exact. A successful intermediate check alone cannot certify later guards, a postcondition or the compiler. An exhausted budget stops verification. The [experiment and controls](../research/048-results.md) cover this particular solver configuration.

### Pairs of divisions

The `operand_ranges` rule applies only to a machine addition, subtraction or multiplication in a scalar body. Each operand must itself be a quotient or remainder by a nonzero literal. The solver has already established the safety of every child computation when the outer operation executes. In particular, both numerators have values of their machine type. Signed division and remainder still require a check against the minimum value divided by −1.

For each operand, propose a finite interval using its entire input type. For quotient use both endpoint quotients with truncation toward zero. For remainder by k, use 0 through |k| − 1 for unsigned inputs and 1 − |k| through |k| − 1 for signed inputs. Test the four corner results in mathematical integers. Then require an unsatisfiability proof that **no pair** of independently chosen typed numerators can violate either interval under the exact division semantics. This covers all pairs reachable on the actual path. Satisfiable interval checks cannot refute the program. An insufficient rectangle or failed suggestion falls back to the existing guard query. As for every other query, solver failure or an exhausted budget gives an unresolved result.

The rule changes one overflow check only. No abstraction is used for casts, the returned value or subsequent postconditions. See the [experiment](../research/049-results.md) for cases where an alternative using the original numerators timed out.

### Finite cross-check

`axc verify FILE --enumerate [--timeout-ms N]` uses the concrete interpreter independently of the optional SMT solver. Compute the exact cardinality of the **typed** input product before applying any precondition. A nullary signature has one tuple. More than 65,536 tuples rejects this method with `unsupported`. There is no sampling. First evaluate the precondition at every input and demand a nonempty admitted domain. Then check the body and postcondition at every admitted input. Reject an undefined precondition even on a value that the author intended to exclude. A concrete failure must replay. A complete proof reports `pre_checked == domain` and `executed == admitted > 0`. Incomplete or timed-out enumeration never counts as proved.

This method checks the specified interpreter semantics and depends on correct enumeration. It cannot certify native lowering. It has a separate evidence key and does not replace the ordinary symbolic proof required for verified publication or native optimization.

For symbolic checks the unsigned integer view of a bit vector converts back to a narrower vector by selecting low bits or to a wider vector by zero extension. The conversion computes the exact residue. A narrowing cast has its own guard that compares the entire original unsigned word to the new maximum. No overflow obligation is discharged by truncation.

### Masked shift evidence

When a logical right shift is an argument to unsigned bitwise AND, OR or XOR, the verifier uses a width-preserving logical bit-vector shift. It generates the same count guard. For a legal count and unsigned operand this is division by the corresponding power of two rounded down. Integer arithmetic retains the finite count dispatch. The [regression](../tests/test_bits.py) compares both interpretations at every legal count for u8 and u32 and checks rejection beyond the range.

Familiar [function edits](edits.md) may use simultaneous bindings, numeric tests and eager boolean operations. These lower to existing core nodes. For `and` and `or` the core still evaluates the second operand only when necessary. [Synthesis](synthesis.md) can prove uniqueness independently of the original implementation.

[Flow builds](flows.md) also use exact operation paths for proof-guided arithmetic. A guarded audit build retains all checks. Flow entry, prior state and key bounds remain checked in both modes.

[Bounded sequences](batches.md) reuse the checked expression language on u32 elements and accumulators. The element and accumulator scopes are separate from scalar definitions. Binary programs require declared temporary storage and an explicit stream grant.

A [guided preview](sessions.md#preview-a-proved-edit) runs the original and edited bodies through this interpreter. It only includes legal inputs. It supplies neither an expected value nor a proof that the edit matches the request.
