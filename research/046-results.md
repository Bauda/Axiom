# 046 · Infer new settings from the previous program

**16 December 2026 · Compiler development results.** [Protocol](046-design.md) · [Frozen projects](../bench/default_cases.py) · [Control methods](../bench/default_controls.py) · [Search](../axiom/defaults.py) · [User guide](../spec/modules.md#infer-new-settings)

A library can add an argument without requiring a model to rediscover its value. In the [timer example](../examples/timer.axm), the previous test was `n // 60000 >= 15`. The current function needs the cutoff as its first argument. With `--defaults` the compiler finds `900000`, checks that the new API accepts every original input and compares every surviving routine. Boundary probing found it in one proposal in development. Plain fitting ran out of retained examples after 22 proposals. Three other controls also found it. This example was excluded from the test set.

## Decision

We selected fitting with adjacent probes, exposed only by explicit request. It completed **46/48** on both systems and used **57.1% and 56.1% fewer complete proposals** than ordinary fitting, with slightly lower total elapsed time. This met the protocol's work and acceptance requirements. The observed quality difference over fitting was +8.33 points [0, 20.83]. The interval includes zero. We cannot claim a quality advantage over any of the four controls. Quantifying every input was competitive and completed all 48 on Linux. It missed two tasks on Windows. The chosen search gave the same decisions and snapshots on both systems and had lower total time and a shorter observed latency tail than quantification. It misses both layouts of a narrow-window rule. See below for the failure.

## Results

[Windows data](046-windows.json) · [Linux under WSL2 data](046-linux.json) · [Interpreter and isolated native checks](046-recheck.csv)

Each cell lists Windows then Linux on the same host. We used the dev29 compiler with the proposed search, Z3 4.15.4 and a twelve-second cooperative migration budget. The fixed matrix had 24 projects in two library layouts, with unrelated local inference active. Time includes failed work, initial and final checks and comparison, excluding file installation. Queries include verification, attempts at fitting and any explicit solver queries for a distinguishing input. Proposals count complete settings advanced to a full-domain check. `examined` in the data counts explicit assignments in enumeration. It is zero for symbolic fitting.

| Search | Complete of 48 | Seconds | Median ms | p95 ms | Queries | Proposals | Replayed differences |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Mined | 42 / 42 | 7.890 / 6.864 | 123 / 112 | 454 / 368 | 1,891 / 1,891 | 161 / 161 | 119 / 119 |
| Mined with probes | 44 / 44 | 7.415 / 6.766 | 107 / 98 | 489 / 402 | 1,873 / 1,874 | 93 / 94 | 49 / 50 |
| Quantified | 46 / 48 | 8.566 / 7.783 | 121 / 124 | 629 / 374 | 2,047 / 2,098 | 46 / 48 | 0 / 0 |
| Fit | 42 / 42 | 7.931 / 7.119 | 165 / 132 | 292 / 256 | 2,356 / 2,346 | 226 / 221 | 184 / 179 |
| Fit with probes | 46 / 46 | 7.276 / 6.697 | 130 / 125 | 279 / 247 | 2,162 / 2,162 | 97 / 97 | 51 / 51 |

The selected search made 2,799 old-program executions per host including 2,566 probes. Fitting used just 366 / 361 old executions. Driven by counterexamples alone, it used many more complete proposals. Mined search examined 64,602 / 64,476 explicit assignments, and mining with probes examined 62,412 / 62,712. Every fit query could consume up to 750 ms. A failed query was recorded and skipped. Only quantified search had inconclusive fitting queries, two on Windows and one on Linux. Across all methods the status changed on two jobs and the resulting snapshot differed on one additional successful job, `difference/named` with plain fitting. Interchangeable argument orders there preserve the absolute difference.

### Paired results

The table gives gains in percentage points and ratios of sums for fitting with probes relative to the named control. Brackets give 95% intervals from 10,000 paired project resamples, keeping both layouts together. Ratios below one use less time or work. These are development results on constructed projects, with no inference cost assigned to this operation.

| Control and system | Points | Time ratio | Proposal ratio |
| --- | ---: | ---: | ---: |
| Mined, Windows | +8.33 [0, 20.83] | 0.922 [0.819, 1.047] | 0.602 [0.301, 0.953] |
| Mined, Linux | +8.33 [0, 20.83] | 0.976 [0.868, 1.092] | 0.602 [0.301, 0.953] |
| Mined with probes, Windows | +4.17 [0, 12.50] | 0.981 [0.849, 1.154] | 1.043 [1.000, 1.178] |
| Mined with probes, Linux | +4.17 [0, 12.50] | 0.990 [0.870, 1.151] | 1.032 [0.980, 1.167] |
| Quantified, Windows | 0 [−10.42, 8.33] | 0.849 [0.661, 1.100] | 2.109 [1.085, 4.000] |
| Quantified, Linux | −4.17 [−12.50, 0] | 0.860 [0.650, 1.083] | 2.021 [1.042, 3.833] |
| Fit, Windows | +8.33 [0, 20.83] | 0.917 [0.752, 1.098] | 0.429 [0.201, 0.767] |
| Fit, Linux | +8.33 [0, 20.83] | 0.941 [0.796, 1.090] | 0.439 [0.206, 0.780] |

### What failed

* Both enumerators exhausted their assignment budget on both layouts of `calibration`. Mined search and ordinary fitting ran out of examples on `deadline`. Fitting also missed `extent` this way. Probes recovered these latter two tasks.
* Both mined and fitted searches, including their probing variants, failed `duty` in both layouts. The old program is true for a single hour, from 75,600 through 79,199, in the full u32 domain. After 22 proposals the retained examples still had no opposite result to start bisection. The quantified control handled this pair. An alternative is to ask the solver for a missing result or directly for a pair of legal neighboring inputs where the old result changes.
* The quantified method missed `rent/named` and `pages/named` on Windows. Both involve divisors that are unknown during fitting. Each had an inconclusive fit query. On Linux both succeeded. These differences do not establish that one OS is preferable.
* External validation initially stopped after 111 entries because a mathematical precondition lacked native lowering. [050](050-results.md) added the missing checked operation. We kept both search runs, restarted validation and reproduced the first 111 records exactly. The completed run covered 98 distinct snapshots, 294 entry programs and 1,939,164 input tuples each in the interpreter and isolated Linux executables. All matched. Every successful output passed the independent scope check. Every failed attempt left its destination absent.

After integrating `--defaults` in dev31, both hosts separately reproduced all 46 selected snapshots and both unresolved outcomes from the Linux capture. The ordered snapshot digest including null failures was `8f68f5032fc44c5d7b491e461cd788a1d6fc429fedd8eec6d87d630ac508a499` under `046-replay`.

## Reproduce

From the revision introducing this note, first analyze the published observations. This checks schedules, the initial fixture digest, scope, retained snapshots, work limits and regenerated expected tables. For a fresh replication collect once per operating system using fresh paths. Generate the native table on Linux with [the execution judge](../eval/README.md). Every distinct adapter and both clients must run. Do not mix newly captured attempts with an old execution table.

```sh
python -m bench.defaults report research/046-windows.json research/046-linux.json research/046-recheck.csv
python -m unittest discover -s tests -p test_defaults.py -v
python -m bench.defaults replay research/046-linux.json
python -m bench.defaults collect ../local-windows.json
python3 -m bench.defaults collect ../local-linux.json
python3 -m bench.defaults native ../local-windows.json ../local-linux.json ../local-native.csv
python3 -m bench.defaults report ../local-windows.json ../local-linux.json ../local-native.csv
```
