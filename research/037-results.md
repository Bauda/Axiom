# 037 · A verified distance for unsigned scores

**16 December 2026 · Compiler fix and retrospective replay.** [Checks](037-design.md) · [Rule](../spec/edits.md#checked-magnitude-and-distance) · [Public replay rows](037-replay.csv) · [Regression tests](../tests/test_distance.py)

The earlier checked expansion of `abs(x)` evaluated `0 - x` on a positive unsigned value. The verifier reproduced the failure at `x = 1`. For `abs(x - y)`, even the inner subtraction could fail at `x = 0, y = 1`. This cost two of the three passing Python changes to the scorekeeper when the same edits went through Axiom in [031](031-results.md#comparison).

**Shipped in 0.1.0.dev22.** The familiar editor recognizes distance as a unit and subtracts the smaller endpoint from the larger. It uses zero as the second endpoint for unary magnitude. The compiler retains ordinary checks on each endpoint and on the final difference. Unrelated subtraction, nested intermediate faults and invalid calls still fail. Previously stored prefix expressions remain unchanged. Agents can discover the rule with `axc docs search "absolute distance" --type u32 --budget 400 --json`.

## Independent checks

We verified agreement with a conditional branch over mathematical differences across all u8 and u32 inputs, plus signed i64 pairs of the same sign. The unrestricted signed version was refuted with a replayed overflow. The extreme distance between two legal i64 values can exceed the type's maximum.

On both Windows and Linux x86-64, all 65,536 u8 pairs matched independent integer absolute differences in the interpreter and in each of three native builds. These were guarded O0, guarded O3 and release O3. There were zero mismatches. Other tests cover the signed minimum, hidden operand overflow, a zero divisor, lazy execution, nested distances, a shadowed name and template expansion limits.

## Known-answer replay

Run the earlier direct editors again on every original response in scope. Validate each original study source digest, order, model, answer binding, grade, judge environment, preparation time and generation meter. Use the original admission check and the ordinary checked familiar projection with the corrected compiler. Native execution remains isolated. The original 90-second combined limit applies. No new generations and no replacement of the original scores.

| Original view | Attempts | Old passes | New passes | New native tables | Checked inputs on passes |
| --- | ---: | ---: | ---: | ---: | ---: |
| 020 expression | 120 | 12 | 12 | 44 | 32,992 |
| 020 expression with location hints | 120 | 20 | 20 | 87 | 52,208 |
| 031 expression with location hints | 120 | 17 | 19 | 85 | 23,456 |

The only two changes were the predicted recoveries on `rally_1`, seeds 310319 and 310337. Each passed all 200 inputs. The change in that view was +1.67 percentage points [0.00, +5.00] with 10,000 paired application resamples seeded 31037. The replay now ties the 19 Python passes. No study gained a newly executable incorrect response. Counts of missed changes and regressions stayed identical in all 358 unchanged outcomes.

In total, 216 executions covered 381,816 transitions. The 360 outcomes were 51 correct, 165 wrong, 73 failed verification, 49 length stops, 20 malformed and two type errors. New grading consumed 117.27 seconds summed over attempts on a shared workstation. The original model and preparation records remain in [020](020-attempts.csv) and [031](031-attempts.csv). These are selected historical workloads with a known failure. They cannot establish generalization or an economic advantage.

## Reproduction

Use the revision introducing this note. With the verification and native extras installed run

```sh
python -m unittest discover -s tests -p test_distance.py -v
axc docs get recipe.distance --json
python -m eval.distance_replay research/037-replay.csv
```

A full replay requires the original sealed local study directories and the [Linux environment](../eval/README.md) with the pinned [Marv](../eval/marv/README.md) control available for the judge identity check. Use `python3 -m eval.distance_replay ../fresh.csv --collect ../trial020 ../trial031`. For new replications first run the [020](020-design.md) and [031](031-design.md) protocols on their own frozen revisions. Save the resulting reports as `020-attempts.csv` and `031-attempts.csv` in a new directory. Pass `--references PATH_TO_THAT_DIRECTORY` on collection and analysis to compare against those original receipts. The published rows contain no model text.
