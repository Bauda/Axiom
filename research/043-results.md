# 043 · Retiring two APIs together

**16 December 2026 · Compiler experiment.** [Protocol](043-design.md) · [Windows](043-windows.json) · [Linux](043-linux.json) · [Independent execution](043-native.csv) · [Scope](../spec/modules.md#retire-a-dependency)

In each small application the owner authorized removing one package, using one specific replacement and changing call destinations. The old code was the only precise specification of the migrated behavior available to the compiler. Adaptive search produced **40 complete migrations out of 40 on each system**. This is 20 authored examples under two name orders. No language model selected or wrote the adapters.

## What makes the search work

A program can return a legal value and still corrupt the customer-visible result of an upgrade. For example, two status tests can agree on the byte values 0, 1 and 255 while disagreeing on 36. Grouping by initial results can collapse both into one candidate. When a proposed change fails, compare the actual old program and the proposed one under their common input domain. A real differing input becomes another probe for the next enumeration. A possible abstract failure under a weak component guarantee calls for a different remedy. Keep implementations passing through that interface separate. See [the implementation](../axiom/retire.py) and [the distinction between witnesses](033-results.md).

In the external client, an unused receipt routine might still depend on the old API. Check all deleted routines with retained callers at their old interfaces, plus every surviving binding in the reloaded graph. If any check fails, publish nothing. [The study harness](../bench/retire.py) separately reconstructed and compared the permitted edits, including exact client preservation, two adapters calling only approved functions, argument scope and unchanged signatures.

## Complete migrations

| Method | Windows | Linux | Trees examined, Windows / Linux | Proposals, Windows / Linux |
| --- | ---: | ---: | ---: | ---: |
| Single calls | 10 | 10 | 252 / 252 | 22 / 22 |
| All trees | 35 | 36 | 9,197 / 9,198 | 413 / 414 |
| Group on small seed | 23 | 23 | 2,583 / 2,583 | 69 / 69 |
| Group on extended edges | 32 | 32 | 3,822 / 3,822 | 76 / 76 |
| Adaptive | **40** | **40** | 3,824 / 3,825 | 133 / 133 |

Adaptive search gained **75 percentage points [55, 95]** over single calls on both systems. Fifteen of the twenty feature sets were deliberately designed to need more than a single call. That comparison verifies a capability, with a large effect partly determined by case construction. Against the strongest simpler baseline, unmerged trees, the differences were **+12.5 [0, 27.5]** on Windows and **+10 [0, 25]** on Linux. Both intervals include a tie. Differences were +42.5 [22.5, 62.5] against the small seed and +20 [7.5, 35] against extended edges in both environments. These are paired 95% intervals from 10,000 resamples of whole migrations, keeping both layouts together. Both systems ran on the same hardware.

Unmerged search exhausted the 48-proposal limit in both layouts of `tiles` and `gate`. It also timed out in one `exposure` run on Windows. That was the only cross-system change of status or result snapshot in the 200 matched attempts. Adaptive search had 48 replayed failures including 41 different calculated outputs, and five insufficient contracts. Another order of legal solver witnesses can change the work. Neither completeness nor deterministic search effort is guaranteed.

## Costs

| Method | Windows seconds | Linux seconds | Windows median / p95 ms | Linux median / p95 ms | Solver calls, Windows / Linux |
| --- | ---: | ---: | ---: | ---: | ---: |
| Single | 3.727 | 3.333 | 63.71 / 195.96 | 56.44 / 177.98 | 1,566 / 1,566 |
| Trees | 33.491 | 29.738 | 219.70 / 2,228.52 | 190.38 / 1,955.48 | 8,691 / 8,755 |
| Observed | 6.398 | 5.592 | 149.46 / 321.45 | 130.75 / 240.38 | 2,713 / 2,713 |
| Edges | 8.793 | 7.698 | 158.16 / 321.09 | 142.62 / 269.25 | 3,136 / 3,136 |
| Adaptive | 12.308 | 10.647 | 205.12 / 506.46 | 177.81 / 445.60 | 4,285 / 4,291 |

Each time includes the search, verification and reconstruction on all tasks including failures. It excludes JSON file input, final file installation and external checks. The fixed alternatives can return sooner by abandoning a migration. The times are development measurements during unrelated inference, separate from runtime benchmarks.

## Checks and limitations

The [independent formulas](../bench/retire_cases.py) cover both API boundaries, the entry and the otherwise uncalled client. Each environment solved the same 40 with the same final adapters. Across all methods there were 40 original and 40 distinct revised documents. The Linux judge checked **320 native programs and 3,543,056 results** against the formulas, plus the same inputs through the interpreter. No output differed. The byte and bounded signed domains were exhaustive. For the two unsigned 32-bit projects we used selected inputs. Separate tests remove a necessary operation, force a late discrepancy in a second adapter, attempt transitive dependencies outside the approved package and preserve a preexisting output file.

The [prospective design](https://github.com/Bauda/Axiom/commit/066af2917f88afe767f584b9e7b8b3c4df7c373a) preceded the benchmark. Measurements used the proposed compiler on dev25. We exposed the adaptive method in dev26, including the independent edit-scope check in the command itself. Both systems reproduced all 40 saved adaptive snapshots after this addition. The replay digest was `1cd9fcfddace21a0da8f3abe5ad604a5442ca80aa468b7c1bb52a25e9554f9e7`. Controls remain available through the benchmark. Larger dependency graphs, changed signatures, effects, API selection from natural language and migrations needing new arithmetic are outside this result. The next comparison should ask a local agent to complete a feature change alongside a migration.

## Reproduce

Run the first two commands on the published data. To repeat the experiment, run the first collection in Windows and the second on Linux with the verification extra and fresh output paths. Finish with the native extra and [isolated Linux runner](../eval/README.md).

```sh
python -m bench.retire report research/043-windows.json research/043-linux.json research/043-native.csv
python -m bench.retire replay research/043-windows.json
python -m bench.retire collect ../windows.json
python3 -m bench.retire collect ../linux.json
python3 -m bench.retire native ../windows.json ../linux.json ../executions.csv
python3 -m bench.retire report ../windows.json ../linux.json ../executions.csv
python3 -m unittest discover -s tests -p test_retire.py -v
```

Names in the second layout are reversed within the library while calls are updated consistently. Keep all 200 attempts per machine, including search exhaustion and limits. A new measurement can vary in timing, witness choices and completions.
