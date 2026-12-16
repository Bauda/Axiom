# 034 · More correct options, unchanged first choice

**16 December 2026 · Compiler development experiment.** [Protocol](034-design.md) · [360 searches](034-menus.json) · [Native checks](034-native.csv) · [Implementation](../axiom/wiring.py) · [Agent example](../spec/modules.md#choose-between-calls)

Remove the requested formula from both the target and its caller. Supply one to four examples. On these 20 reused calculations the compiler's first choice solved 65 of 120 tasks in all three conditions. With extra inputs whose answers were **unknown** to the compiler, the correct behavior appeared somewhere in the first six choices on 112 tasks, up from 69. We adopted the mixed probes in `axc module suggest`. Selecting among the options remains a separate decision.

## Why extra inputs help

The search merges terms seen to have the same behavior. With one example an identity function and many different clamps can all give the same answer. The compiler can try other inputs, without knowing which outputs are right, to prevent premature merging. It can then show a question that distinguishes the survivors.

| Initial observations | First correct /120 | Any correct /120 | One label /40 | Two /40 | Four /40 | Options total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Labelled examples | 65 | 69 | 17 | 20 | 32 | 132 |
| Plus fixed inputs | 65 | 99 | 27 | 33 | 39 | 376 |
| Plus mixed probes | 65 | 112 | 34 | 38 | 40 | 434 |

The final three coverage columns each include 20 calculations and both catalogs. All methods retain the same proof feedback. A replayed counterexample can introduce an unlabelled input even for the first method. This happened often enough to leave four menus with multiple choices in that control. Coverage is the ceiling for a selector limited to these choices, **not an agent score**.

Compared with the first method, mixed probes gained **35.83 percentage points** in coverage, paired 95% interval [20.83, 51.67]. Compared with the fixed inputs the gain was **10.83** [1.67, 21.67]. All first-choice differences were zero [0, 0]. The resampling unit was a calculation, with all six tasks together, 10,000 resamples. These figures clear the [development adoption rule](034-design.md). The authors knew the targets. These programs were engineered for a prior study of five-call composition. Do not extrapolate the rates to new work.

## Limits of asking questions

The mixed method exposed a correct option on all 60 plain catalogs and 52 of 60 crowded ones. All eight misses reached the six-option cutoff. In the single-example bonus calculation, for instance, the menu filled with different ways to test positivity. None handled the required divisibility condition.

Thirty mixed menus had a single choice. For the other 90, averaging over choices uniformly within each menu and then over menus gives **1.448 questions**, worst case four. Fixed inputs yielded 80 ambiguous menus averaging 1.363 questions, at most three. Labels alone yielded four averaging 1.292, at most two.

As a diagnostic after freezing, answer every question with the independent oracle. The mixed method asked 135 questions. In one task the desired answer was absent. **Seven more ended at an incorrect choice even with perfect answers.** The distinguishing questions are sufficient to identify any option that is present. They can miss behavior outside the menu. Always inspect the chosen expression and exercise additional cases. The editor accepts an explicit composition outside the list and rechecks it from the supplied source.

## Work and validation

| Initial observations | Median ms | p95 ms | Total s | Solver queries | Typed applications |
| --- | ---: | ---: | ---: | ---: | ---: |
| Labels | 105.6 | 199.4 | 13.51 | 6,530 | 22,275 |
| Fixed | 145.4 | 765.1 | 26.03 | 8,962 | 518,828 |
| Mixed | 167.3 | 671.2 | 29.06 | 8,961 | 347,280 |

Windows measurements include all attempts, in process, under concurrent local inference. No attempt timed out. Six mixed searches stopped at the typed application cap and three at the proposal cap. Previously verified options remained available. Some proposals are shared across example counts and treatments.

For every printed expression the judge rebuilt the module, checked scope and verified the result. It replayed every question and every label. **300 distinct modules** produced 87,572 interpreter results, all identical to the isolated Linux native results. Forty modules matched every oracle output. A full second search in Linux returned the same proposals, ordering, questions and stop causes on all 360 attempts. Five rows differed in counts of solver queries or applications examined. Excluding `ms`, `queries` and `examined`, both row lists have `digest("public-menus", rows)` equal to `436e0fd0137eb8c3aa183c4f79e193d6e5ccefb4eb7b0acabbf2fc821820072f`.

## Reproduce

Use the revision introducing this note. With the installed verification extra, run the last command to replay the interpretations and check the coverage of the supplied native receipts. For a fresh native run use the [Linux judge](../eval/README.md) with the native extra and new paths.

```sh
python -m bench.wiring prepare ../tasks.json
python -m bench.wiring collect ../tasks.json ../menus.json
python3 -m bench.wiring_score ../menus.json ../native.csv --collect
python -m bench.wiring_score research/034-menus.json research/034-native.csv
```

[Generation](../bench/wiring.py) uses the task file without consulting any other answers. [Scoring](../bench/wiring_score.py) restores the functional oracles and compares every legal input. The next test is a model comparison with written requirements, new applications, public test feedback and an option to write a different expression.
