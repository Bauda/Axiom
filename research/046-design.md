# 046 · Infer new settings when a library changes its signature

**16 December 2026 · Compiler development protocol.** [Migration precursor](043-results.md) · [Evaluation on byte-sized adapters](044-design.md) · [Module semantics](../spec/modules.md)

## A failure with three functions

A timer now accepts the cutoff as a second argument. The previous version checked elapsed milliseconds in complete minutes. The old implementation knows which cutoff works. Without it the new API is incomplete.

```json
{
  "format": 1,
  "entry": "client.due",
  "bindings": {
    "old.overdue": "def overdue n:u32 -> bool effects pure body ge div n 60000 15",
    "new.due": "def due threshold:u32 n:u32 -> bool effects pure body ge n threshold",
    "client.due": {"signature":"def due n:u32 -> bool effects pure","let":[["due","old.overdue","n"]],"body":"due"}
  }
}
```

On dev27, `axc module retire timer.axm old --using new --as bridge` returned `search_exhausted` after examining one application and making zero proposals. The only possible direct call in the current grammar repeats the input. A manually supplied `900000` as the first argument works. This case is for development only. No proposal here should change the old permission or silently invent a setting without an explicit request.

[SOAR](https://aidanby.github.io/files/splash2020.pdf) studies API migration by synthesis. [Synthesising Programs with Non-trivial Constants](https://theory.stanford.edu/~barrett/pubs/ABB%2B23.pdf) studies search for constants using theory solvers. We test a specific refinement of value inference where a verified old program can be queried on new inputs and disagreement witnesses are available. We make no priority claim for the general technique.

## Hypothesis

One distinguishing witness can require many iterations before a proposed threshold is exact. Given two legal inputs that differ in one numeric argument and on which the old program returns different values, try to find two **adjacent** arguments with unequal old results. Repeatedly halve the interval, keeping an unequal pair. Drop the probe if it would step outside the legal domain. This needs no assumption of monotonicity and can find an interior boundary. The adjacent inputs can rule out a large set of settings in one solver query. Include these inputs in a strong, simple search as well. If observed settings are easy to mine directly, there may be no reason to infer them symbolically.

Generate one call per adapter. Use each of the old function's one or two inputs exactly once. Permit any type-preserving permutation and one or two additional Boolean or integer constants in the remaining positions. Keep the same effects, signature, result type, callers and disjoint namespace checks as 043. Consider only approved functions with at most four parameters. Reject arbitrary new expressions, nested calls, undeclared bindings and implicit conversions. Check every accepted adapter against the entire old domain and check every surviving binding after reloading the serialized result. Tests can select proposals. Only the complete proof can authorize publication.

## Controls

| Method | Find settings | Seek adjacent unequal results |
| --- | --- | --- |
| mined | Enumerate values including source literals, closed constant expressions, simple arithmetic combinations, observed inputs and outputs, neighbors and type limits | No |
| edges | Same enumeration with the extra probes and values | Yes |
| quantified | Ask for a setting that works for all legal inputs in one quantified query per call shape | No |
| fit | Solve the finite observations for typed settings, then add real distinguishing witnesses | No |
| boundary | Same symbolic fitting with extra probes | Yes |

All controls may inspect the original verified source. Try the same typed call shapes. Retain up to 24 concrete tests, 48 full proposals and 24,576 explicit settings per endpoint. Use at most 32 bisection steps per selected pair and a total of 256 extra old-program executions for probing per endpoint. Keep a 12-second cooperative budget per migration, including original verification and final comparison. Charge every discarded proposal and failed task. A method that cannot decide a case gets no credit. Never treat a failed search as a proof of impossibility. Keep failures of abstract modular obligations separate from executable counterexamples.

## Test and decision

Write 24 new development projects, six each for limits and decisions, affine conversions, grouping and scaling, and conditional or multi-argument policies. Use realistic old code, weak contracts, distractors, at least eight two-setting changes, at least four two-input changes, Boolean settings and signed arithmetic. Cover small domains and 32-bit inputs. Include both explicit and derived settings. One endpoint per project, with two clients including one outside the entry call tree. Repeat each project with the order of the library names reversed. Check exact answers in separate formulas. Test all legal input tuples for byte and Boolean products. For larger domains use seeded inputs, relevant cutoffs, extreme values and their immediate neighbors. Cover the old and every distinct proposed solution at the adapter and both clients with the interpreter and isolated native execution.

Publish the cases before collecting scores. Interleave all five methods with seed 460511 and repeat the matrix on Windows and Linux under WSL2. No inference in this test. Any incorrect accepted solution, edit outside the grant or disagreement with external execution blocks adoption. Group the two layouts in each of 24 projects. Report counts, time, solver work, changed statuses, retained snapshots and 10,000 paired project bootstrap intervals at 95% with seed 460513.

Predict the boundary method will solve at least 90% on each host and more than mining alone. Require a positive lower bound and at least five observed percentage points for a quality advantage over a control. Against ordinary fitting, also consider a saving of at least 30% in total full proposals with equal or better acceptance and no more than 25% extra total elapsed time. Inspect losses individually. Compare all controls, including quantified search and mining with probes, before selecting. Favor the simplest reliable method if the additional mechanism has no measured benefit. Require at least 90% acceptance on both hosts and passing safety checks to expose any new option. Keep the existing migration interface unchanged by default. This is a bounded compiler capability test. It cannot establish a model or cost advantage.

## Programs frozen before search

The [24 projects](../bench/default_cases.py) contain 13 two-setting changes and six projects with two original inputs. Their 128,829 distinct case and input pairs per layout include exhaustive small domains. Use 4,096 seeded draws before deduplication and additional boundaries on wide domains. Each fixture supplies the original document, an independent calculation and one reference replacement. The inputs to search contain only the original document and the three namespace names. The ordered digest of original and reference snapshots across both layouts is `2a0c34544b7e84f5d75c02485e04d3f80d4b1af281fb944e0aeeaf2a68d04097` under `046-admission`.

During admission on dev27, an unrelated product proof timed out for the width library before migration. Keep this program unchanged. Evaluate [a verifier improvement](047-design.md) before running any migration methods on this set.
