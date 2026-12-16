# Native execution 1

The Axiom frontend checks source and the verifier discharges all required scalar obligations before lowering. `axc build FILE -o NEW_PATH` emits LLVM IR, verifies it, runs LLVM's level 3 optimization pipeline, verifies the optimized IR and emits a native object. The linker combines this object with a small C argument and output driver. No Axiom expressions are translated to C or Rust. The product needs no interpreter, solver, Python installation or GPU.

The target is generic x86-64, small code model, position-independent code, native Windows MSVC COFF or Linux ELF. The driver owns the arrays for the internal `ax_eval` symbol. Pointers designate aligned, live, nonoverlapping signed 64-bit slots, one input slot per formal and one output slot. This is a private ABI. Integers and booleans are range checked before truncation. No source-level foreign calls exist.

Machine arithmetic uses [LLVM overflow intrinsics](https://llvm.org/docs/LangRef.html#arithmetic-with-overflow-intrinsics) in the fully guarded lowering. Use `axc build FILE -o NEW_PATH --guarded` to select it. Branches evaluate only the chosen arm. Both policies check inputs, preconditions, narrowing and division.

The default optimized lowering may replace guarded body addition, subtraction and multiplication with plain LLVM instructions at that width. Each site must have a fresh proof of absence of overflow for that exact tree path and operation. It may also replace `((x % m) + (y % m)) % m` for unsigned operands and a positive literal modulus with an i64 sum, one reduction and a checked conversion. The replacement needs its own successful verification and a proof of all-input equivalence to the verified original. If the optional proof is unavailable the compiler keeps the original. A replay inconsistency blocks compilation. The manifest records both content identities, proof keys and discharged sites.

The frontend emits no unchecked overflow or alias promises. Postconditions are erased only after proof. See [mathematical checks](#mathematical-checks) for the representable subset of entry contracts.

A standalone program accepts the declared positional arguments, prints one decimal integer or lower-case boolean and exits 0. Exit codes are 2 for invalid inputs, 3 for a false precondition, 4 for arithmetic overflow, 5 for division by zero, 6 for batch I/O failure and 7 for an invalid shift count. Codes 4, 5 and 7 indicate a compiler problem if reached through a verified program. Batch mode `--batch` reads one input tuple per line and prints one result or `!` followed by the error code. It rejects lines longer than 2,047 bytes, embedded zero bytes and noncanonical numbers. Unlike the compiler CLI the executable uses plain text.

Before an [LLVM shift](https://llvm.org/docs/LangRef.html#shl-instruction) the lowering checks the count against the operand width. For left shifts it then checks that shifting the result back recovers the original operand. Both lowering policies keep these checks in their initial IR.

Builds require a fresh output path and a filesystem supporting same-volume hard links. Failed verification or linking leaves previous artifacts intact. The manifest separates build inputs, object bytes and the final linked file hash. Toolchain timestamps can affect the latter. No byte-for-byte reproducibility or formal backend proof is claimed.

## Mathematical checks

For scalar and module preconditions the compiler assigns one signed representation to all logical integers. Use 64, 128 or 256 bits. The [width calculation](../axiom/widen.py) computes an upper bound on the magnitude of **each intermediate** over all typed inputs, without relying on the truth of the precondition. If any bound exceeds 2²⁵⁵ − 1, return `native_unsupported` with the required bit count for this estimate. A conservative rejection can occur even if all actual values would fit. The interpreter and symbolic verifier retain mathematical semantics.

Use the machine domain after a checked machine operation and the absolute value of a literal. For addition and subtraction sum the two magnitude bounds. For multiplication multiply them. For min, max and conditional results take the larger bound of either value. Visit nested expressions even when the parent is Boolean or a checked cast. For a nonzero integer divisor the magnitude of a floor quotient cannot exceed the numerator magnitude. The corresponding remainder magnitude is strictly less than the divisor magnitude. The compiler retains zero checks. The upper bound must fit strictly below the magnitude of the signed minimum. This also makes intermediate negation of a signed operand representable. When narrowing a logical value, check both limits *before* truncation. No change to machine arithmetic or body typing is implied.

### Signed division

[LLVM signed division](https://releases.llvm.org/20.1.0/docs/LangRef.html#sdiv-instruction) rounds toward zero. For mathematical integers Axiom divides nonnegative magnitudes first. A 64-bit implementation uses unsigned division and remainder. Wider implementations consume one numerator bit per iteration. If the prefix already consumed is `q*d + r` and `0 <= r < d`, the next trial is `2*r + bit`. It fits one unsigned word and is below `2*d`. Subtracting d when necessary restores the invariant, while appending the comparison result to q. Iteration count is the chosen width. No additional division library is linked.

Opposite signs negate the quotient. With opposite signs and a nonzero remainder subtract one more from the quotient and replace the remainder magnitude with `d - r`. Give the remainder the divisor's sign in every case. See [the executable checks](../research/050-results.md).
