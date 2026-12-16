# 050 · Preserve mathematical entry checks in native code

**16 December 2026 · Compiler development protocol.** [Scalar semantics](../spec/scalars.md) · [Problem discovered during 046](046-design.md) · [API fixtures](../bench/default_cases.py)

## Failure to reproduce at dev29

The [046](046-design.md) search finished on Windows and Linux. During external validation, 111 of the 294 requested entry builds and checks completed before the first unsupported precondition. The next one made the `epoch` replacement reachable. The new library accepts two u32 numbers only if their mathematical sum fits a u32. It already passes verification. A minimal independent example is

```text
def offset x:u32 y:u32 -> u32
effects pure
pre le add int x int y 4294967295
body add x y
```

At [dev29](https://github.com/Bauda/Axiom/tree/1eff1fc919d4531da099c65cf2505efe1ce7ddda), `axc verify` proves this definition and `axc build` reports `native_unsupported` for the widened integers. Compiling a modular replacement without the check, modifying a fixture or substituting a machine sum would defeat the test. Keep both captured search runs. Repeat the full execution matrix from the start after the backend change. Publication of a migration option depends on those results.

## Proposed rule

Compute one conservative magnitude bound for every logical integer node under the entire machine input domain. Evaluate the precondition at a signed width covering the largest such bound, including both branches. Start with 64, 128 and 256 bits. Reject wider expressions explicitly. Preserve machine operations at their declared widths, including all casts and guards. Keep the mathematical type confined to contracts. Do not change signature, solver or executable body semantics.

The [LLVM 20 language reference](https://releases.llvm.org/20.1.0/docs/LangRef.html#sdiv-instruction) specifies signed division rounding toward zero. Axiom contracts use floor division. Guard against zero, compute unsigned quotient and remainder on magnitudes and adjust the signed result when a negative quotient is inexact. For wide division avoid a new runtime dependency by emitting bounded binary long division. Check signs of the returned remainder and the divisor together. Keep the refusal for an unrepresentable bound. No claim about performance is intended.

## Falsification

* Retain a regression for the original precondition. Exercise nested machine operations, inactive invalid branches, guarded narrowing and values too large for machine words. Reject invalid preconditions and native widths beyond the limit. Test divisors of either sign and signed minima.
* Compare the two standalone builds at O0 and O3 with the independent evaluator on Windows and Linux under WSL2. Include all 65,536 input pairs for a byte-sized signed floor example. Include at least 64 additional generated input predicates over wide values, seeded 500521. For each, include boundaries, random pairs and invalid inputs when expressible at the ABI. Use guarded and optimized O3 plus guarded O0. Require zero false admissions and zero false rejections, including when quotient or remainder affects the decision.
* Repeat all native checks for the original 046 search data on Linux. Check every distinct graph in that union and both clients. Retain the old unsupported diagnostic in the record. Any wrong result blocks adoption even if the original build now succeeds.
