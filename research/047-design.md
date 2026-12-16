# 047 · Can verified operand bounds settle nonlinear overflow checks?

**16 December 2026 · Compiler development protocol.** [Migration experiment](046-design.md) · [Current scalar verifier](../axiom/verify.py)

## Failure during admission

Before measuring any migration method we tried verifying the old and reference programs with the dev27 compiler. The [width application](../bench/default_cases.py) failed to finish a product query under the ordinary three-second limit. Both library names can exhibit the failure. Here is the reduced case.

```text
def apply stride:u8 x:u8 margin:u8 -> u8
effects pure
pre and le x 50 and le margin 10 le stride 4
body mul stride add x margin
```

All admitted products are at most 240. A short Windows diagnostic repeated just the last obligation with 160 ms per query and the existing encoder. Direct checking timed out eight times. A fresh variable for the sum worked eight times, with observed times of 73 to 94 ms. Asking directly for proofs of factor ranges 0–4 and 0–60 succeeded eight times in 2.0 to 2.6 ms. These are calibration observations. The new comparison excludes this exact program.

## Proposed check

Use [interval multiplication](https://davidpichardie.github.io/teaching/M2/SOS/SOS-lecture-05-intervals-galois.pdf#page=36). Given two nonempty, finite integer intervals, the minimum and maximum of their products are attained among the four endpoint products. Fixing either factor gives a linear function of the other, so each extremum moves to an endpoint on each axis. This holds for negative factors and degenerate intervals. Compute the four products as unbounded integers.

Apply the rule only to a nonconstant machine product in a scalar body. Guess ranges from types, input comparisons and expression structure. Treat the guesses as untrusted. When all four products fit, ask the solver whether either exact factor can be outside its proposed bounds on the **original active path**, in the original input domain and precondition. Only an unsatisfiable answer discharges this overflow check. Every child operation must still pass its own guard first. A satisfiable range query may only fall back to the original check. Solver uncertainty cannot authorize an edit. Do not change the meaning of the product, its postcondition or any external call. Keep proof identity separate from earlier versions. An intermediate range check that cannot establish safety is never a bug witness.

## Decision procedure

Compare three methods in randomized order with seed 470503. Use the existing solver request, a fresh named variable for each nontrivial product operand constrained to equal its original expression, and the proposed range proof with fallback. Use the same Z3 build, 500 ms per complete definition, original feasibility and obligation order and ordinary counterexample replay. Evaluate on Windows and Linux under WSL2. Keep every timeout. These are development times during unrelated inference.

Create twelve groups of four related programs. Include byte, unsigned 32-bit and signed 64-bit inputs, positive, negative and mixed intervals, variable addition or subtraction, min and max, conditional paths, division, exact limits and overflowing variants. Declare the expected outcome separately. Use independently calculated extremes, executable witnesses for every rejection and external execution for safe cases. Include direct tests of interval products against finite enumerations, malformed guesses, inactive paths, a dangerous child of a safe outer product and a bad postcondition.

Report correct decisions, timeouts, queries, median and p95 elapsed and total time for each method. Use 10,000 paired resamples of the twelve groups with seed 470509. Require no incorrect result, resolution of the original calibration case, no lost direct decisions and at least 30% less aggregate time or five additional correct decisions on both hosts before enabling any new default. Select on completed decisions first, then total time. Compare against both controls even if a simple alternative wins. Retain the original query as the fallback. No change to machine code generation is proposed.
