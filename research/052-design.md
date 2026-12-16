# 052 · When is it worth searching for neighboring inputs?

**16 December 2026 · Compiler development protocol.** [Observed timeout](051-results.md) · [Current behavior](../spec/modules.md#infer-new-settings)

The `archive` function in 051 accepts a short interval near the signed minimum. In a separate check, asking the default solver for one input that changes the result when incremented exhausted 250 ms, while the direct SMT tactic supplied a witness within a few milliseconds. Very large constants with only one input should be simple to handle in linear arithmetic. Z3 has a [portfolio of tactics](https://github.com/Z3Prover/z3/blob/z3-4.15.4/src/tactic/portfolio/default_tactic.cpp) including [several procedures for linear integer arithmetic](https://github.com/Z3Prover/z3/blob/z3-4.15.4/src/tactic/smtlogics/qflia_tactic.cpp). This observation alone does not establish which internal step took the time.

## Hypothesis

Use an advisory SMT query on the old graph **only when the initial legal examples all give one result**. Ask for up to two neighboring pairs per numeric coordinate with distinct ordered results. Replay them in the interpreter, including their types and preconditions. Discard inconclusive probes. Retain the dev32 fitting method and its single quantified restart. A separate set of probes must never reduce the required checks or extend the budget. The intent is to spend less time guessing the boundaries of rare windows without repeatedly expanding graphs on ordinary updates.

## Diagnostic on previous projects

Use all 24 cases in 051 and both layouts, in interleaved order. Compare these methods before authoring any additional cases.

* **Fallback** is the shipped dev32 method.
* **Early** tries universal fitting immediately for a constant initial sample. If that first pass exhausts choices and work remains, retry ordinary fitting with bisection. This simple alternative may avoid most of the wasted work.
* **Default** adds conditional neighbor queries with the original solver before ordinary fitting. Use bisection on the initial examples, skip it on the new pairs and allow it again on a later counterexample.
* **Direct** does the same with `Tactic("smt").solver()`. It changes only advisory probe queries. All verification, difference checks, fitting and any restart use the original solver.

Keep all limits from 051. The advisory probes spend at most 250 ms per query, two per axis, using the same overall deadline. A restart is charged for all work in both passes. Run the initial diagnostic once on each host with a shuffled order from seed 520701. Count exact successes, unknowns, old evaluations, proposals, probes, queries, median, p95 and total time including unsuccessful work. Report the cost both with and without `archive`. Replay every distinct successful snapshot against the independent interpreter and native tests.

If a method preserves all earlier successes while saving 25% of total time or at least 30% of complete proposals within 1.10 times the total time on each host, run a new study. If multiple methods qualify, prefer a method with no additional solver mechanism when its total time is within 10% of the fastest, otherwise choose the fastest by summed time. These are selection rules on known cases, with no confirmatory inference. Require a fresh protocol and new programs before integration. Keep dev32 if no method qualifies.
