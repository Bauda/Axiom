# 048 · A fast safety check and an exact failure check for products

**16 December 2026 · Compiler development protocol.** [Original design](047-design.md) · [Results and a missed case](047-results.md)

The best method for proving a multiplication fits may differ from the best method for finding an overflowing input. A safe interval rectangle can prove a guard. A rectangle with an unsafe corner tells us only that an overflow is possible if its two coordinates can be attained **together**. It is unsafe to assume reachability. If the solver can exhibit one real input that reaches this exact corner while the multiplication runs, the interpreter can replay it. An unreachable corner gives no evidence about the rest of the domain.

On new products compare three methods under the previous 500 ms definition budget.

1. **Named** introduces equal fresh integer terms for compound factors, the leading 047 control.
2. **Combined** first tries the range proof from 047 when every corner fits, then uses named factors on the exact guard if necessary.
3. **Corners** adds one more conditional query when at least one endpoint product is out of range. Ask for inputs that reach any such pair on the active path. Accept a refutation only after replay of the exact violation. If the query is unsatisfiable, retain the full named check. Keep vacuity, prior guards and all other obligations identical.

Build twelve groups of four new programs. Include compound factors on both sides, signed and unsigned boundaries, computed range limits, conditions, division and correlated operands where endpoints cannot occur together. Test safe and unsafe variants. Use separately specified outcomes with concrete replays, plus isolated native execution in guarded and release modes on the safe programs. Require no false proofs, unreplayed refutations, unsafe scope or extra trust in proposed ranges. Keep failures in the denominator. Collect in shuffled order with seed 480503 on each host. Report counts, calls, time, p95 and paired 95% intervals from 10,000 resamples of the twelve groups, seed 480509. Record endpoint queries and successful replays separately. Replay the selected method over the 48 earlier cases as a second check.

Do not replace naming with a more complex approach if any previously resolved case is lost on either system. Require at least 25% less total elapsed time or five additional correct decisions on both systems relative to naming. Among eligible alternatives prefer more decisions on the worse host, then lower total time over both. Keep combined if corners cannot add at least one decision or save 15% further total time with no quality loss. If a method fails a correctness check, keep the failure and block its adoption. These tests are for the scalar verifier. They cannot establish an effect on model success or compiled speed.
