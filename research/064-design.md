# 064 · Close the gap between admissible prefixes and arbitrary memory

**16 December 2026 · Development design** · [Finite control](063-small.csv) · [Original comparison](063-design.md)

The first small-domain check left 11 of 22 actual equalities unresolved. The input bound explains several. Two records can never exhaust a quota of three and then supply another word. Some longer cases reflect an impossible combination of slots. A running maximum can never be below a previously observed word, but the per-accumulator invariant alone may say nothing about that word. Finally, a plausible affine link over a few words can create an expensive mixed arithmetic query alongside an exact bitwise relation.

The original [063](063-design.md) run established 24 proofs and 24 concrete differences in Together, but p95 was over the two-second target on Windows. The slowest comparisons use both mathematical integers and fixed-width words. Timing will be repeated without simultaneous inference before adopting a default.

## Changes to test

1. **Bounded.** If the limit is at most four, start from the real initial state and symbolically explore every prefix length through the declared limit. Check empty input separately. This is [bounded model checking](https://www.cs.cmu.edu/~emc/papers/Books%20and%20Edited%20Volumes/Bounded%20Model%20Checking.pdf) on a genuinely bounded problem. A proof must cover the entire permitted length range. A failed search over the first four lengths of a longer contract gives no such result.
2. **Within.** Also propose equalities and ordering between state slots of the same program, guarded by their presence flags. Include a candidate for the initial value of a running accumulator before a related unique stage has seen any input. Require proof of initial truth and preservation for every surviving conjunction. Never infer a property solely because two sampled runs agree.
3. **Word.** Avoid accidental mixed arithmetic links by trying a comparison without guessed affine relations first when the program uses word operations. For these programs, preserve unsigned comparisons, min, max and low bits directly in word form when the independently proved types permit. Avoid forcing equivalent conditional word values back into unbounded integer arithmetic. Require symbolic equivalence checks against the existing numeric encoding. On a longer problem try a projected relation before adding continuation predicates. Use a fresh shared budget within each method, including any retry.

Test the additions incrementally. Compare each to the original Together on both small suites. Rerun the full 48-case challenge on both hosts. Construct new cases for short limits, adjacent repetitions and recodings with shared arithmetic and bitwise operators. Include counterexamples that appear only at or just beyond the length cut. Freeze the new cases before measurement.

Require all 22 small equalities proved, all 530 differences replayed, no lost decisive answer on the 48 existing challenges and at least 90% decisive on the new comparisons. Reject any incorrect proof or refutation, any disagreement with the independent reference, or a full-method p95 above two seconds. If individual additions fail, report them separately and retain only those justified by correct new results. No code generation change.

## Stress cases

[Definitions](../bench/sequence_more.py) · [Admissions](064-admission.csv)

Test another 24 proposed rewrites with a paired regression per rewrite. Four count caps generate eight rewrites, including identical source edits judged on opposite sides of the capacity boundary. Eight compare repeated inputs interacting with maxima and eight recode bitwise accumulators after a small-modulus map. Upper bounds range from one word to 65,536. Intended identities come with separate Python calculations on the short example corpus. Each regression has a checked input of its own. A difference at the fifth word specifically challenges the four-word search horizon. Never promote “no difference found” to a proof on a larger domain. Passing this trial would establish a solver feature for this subset. It would leave model performance unmeasured.

Run `python -m bench.sequence_more research/064-admission.csv --check`. Each host reproduced 15,243 reference sequences and detected all 24 deliberate faults before measurement.
