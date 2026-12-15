# 005 · Retaining every legal old answer

**15 December 2026 · Development contracts, no model calls.** [Cases and independent oracles](../eval/contracts.py) · [Observations](005-observations.csv) · [Semantics](../spec/synthesis.md)

[Pilot 003](003-results.md) exposed limits of whole-body proposals. Can the compiler supply the unchanged behavior? The experiment assumes an explicit new contract. For each admitted input the old answer takes precedence if it remains legal. Otherwise there must be exactly one legal answer. A query with two different result variables reveals any choices left open. A verified implementation proves totality. A final query checks that no legal old answer was changed.

Try a policy where a new nationwide option should be available to paying users. The previous policy limits named selections to ten. The new draft only specifies what happens when the nationwide flag is set.

```sh
axc solve examples/coverage.ax --json
axc solve examples/coverage.ax --preserve examples/selection.ax --json
```

The first invocation reports ambiguity for a named selection and exits 3. The second emits a verified proposal. Changing the named limit to eleven would satisfy the new contract, but fails preservation. Neither command modifies the input.

## Results

All figures are for a fixed, self-authored corpus. Each row uses the same safety, nonempty domain, uniqueness and verification requirements. Each row adds a search technique to the previous row.

| Search policy | Equations | Relations | Changes | Total | Median solve ms | p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Copy a direct equation at machine width or reuse | 2 | 0 | 1 | 3/24 | 13.23 | 41.92 |
| Add widening and signed floor corrections | 8 | 0 | 1 | 9/24 | 13.65 | 40.96 |
| Add guarded rules and result isolation | 8 | 5 | 8 | 21/24 | 19.97 | 42.06 |
| Add tight bounds and boolean splitting | 8 | 8 | 8 | 24/24 | 19.93 | 41.68 |

With the previous version withheld all eight partial change requests produced replayable ambiguity. Each of the four policies also rejected all three ambiguity controls and three impossible requests. The latter have u8 results and were exhaustively replayed at a counterexample input. An all-input safety and contract proof was required on every generated definition. For the full policy, the interpreter and isolated native program then agreed with separate Python oracles on 38,987 input tuples. Every other successful proposal received the same checks. No unresolved proofs or mismatches occurred.

The comparison used a preexisting Python process, Z3 4.15.4, at most 3 seconds of solver budget per case, randomized order (seed 505), one trial per cell and an x86-64 Linux guest. Solve time includes unsuccessful proposals and checks. It excludes linking, external validation and writing specifications. The full policy needed a median of eight solver calls per solvable case. These solve times describe a workload mix. They are single-run observations.

The median postcondition had eight whitespace-separated words. A short formal rule can still be hard to get right. This experiment provides no estimate of success on unseen software or the cost of translating prose. There is no random population sample here. The exact counts measure which features handle these cases. No causal inference about model performance follows.

## Prior work and next test

[Program repair without regret](https://doi.org/10.1007/s10703-015-0223-6) uses preservation of existing traces in reactive systems. [Deductive program repair in Leon](https://infoscience.epfl.ch/record/205054/files/main_1.pdf) explores verified repairs guided by existing functional programs. Here the property is pointwise for total pure scalars. The experiment asks whether exposing this as an agent operation can reduce how much policy a model needs to restate. The next test must charge for the actual requirement translation, include syntax-matched controls and compare with ordinary code that calls the old function.

Run `python3 -m eval.contracts run ../contracts.csv` using the [Linux judge setup](../eval/README.md). To recompute the table on any supported host run `python -m eval.contracts report research/005-observations.csv`.
