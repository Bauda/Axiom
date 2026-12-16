# 041 · Retain the rule witness for error reporting

**16 December 2026 · Corrected decision protocol.** [Original design](040-design.md) · [Failure analysis](040-results.md)

In 040, four-value substitution solved the rule feasibility check for selector 400717 on Windows. The next solver query timed out trying to refute its incorrect postcondition. A simpler control completed this proof. That alone rules out adopting the proposed technique under the earlier criteria.

Each rule must be shown feasible before checking its body. A successful feasibility query has already found a valid input and set of invariant rows. When the rule itself produces a wrong reply on most of its inputs, that same assignment can expose it. [KLEE's solver chain](https://github.com/klee/klee.github.io/blob/master/docs/solver-chain.md) also reuses assignments. Here keep at most one assignment, within the current verification and for the current rule only.

When reaching the final postcondition, try to falsify it with that model. Require both the full original symbolic condition to fail in the exact domain and a concrete execution on the interpreter to fail at the same path for the same reason. A miss cannot authorize any optimization, reduce checks on successful paths, or establish that a postcondition holds. Use the ordinary full solver for every unresolved obligation. Preserve error ordering for earlier obligations.

## Test

Compare five methods on Windows and Linux under WSL2. Use direct, direct with witness reuse, simple bound with reuse, four-value lookup alone, and four-value lookup with reuse. Use 1,600 ms per complete proof as in 040. Keep time spent finding witnesses inside that budget. Online inference can run during these checks.

- Repeat the twelve alert programs five times per method.
- Use twelve fresh selector sets, seeds 410301–410312, with all five cases in 040 and an extra false postcondition triggered only at a particular high bit, high position and large serial number. The small witness should miss this error. The full solver must catch it. Check the concrete examples before measuring.
- Keep the failing 400717 postcondition as a separate regression, repeated five times per method.
- Shuffle cases at seed 410317. Rotate methods within each consecutive block of five cases, permuting their initial order at each block. Measure whole verification time, solver calls, probes, fallbacks and the number of postconditions refuted by witness reuse. Report every error and timeout. Resample paired sources within group 10,000 times at seed 410323, with repetitions kept together. Compare lookup with reuse against each control using the ratio of summed times as in 040.

Promote lookup with reuse only with zero wrong decisions, at least as many complete proofs as each control in each group on each host and all high-bit errors detected by full verification. Require all five 400717 attempts per host to fail with a correct diagnosis. Require alert time at most 0.80× direct with each upper 95% limit below 1.00, observed alert time below bound with reuse, and generated time at most 1.25× direct. For adoption also require all 20 service menus to match 039 in order and agree with independent full checking. An incomplete diagnosis is never a successful proof. Test the fallbacks independently. If the combined method fails, keep the direct solver and report why.
