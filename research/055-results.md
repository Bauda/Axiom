# 055 · Ask the old program for two different neighboring results

**16 December 2026** · [Protocol](https://github.com/Bauda/Axiom/blob/134ada9f243955735732291f171af12726ed7357/research/055-design.md) · [Frozen cases and code](https://github.com/Bauda/Axiom/tree/c534ad9e94d5e7df81bc0a9a6ceb63c972d20c64) · [Admission](055-design.md#admission-record) · [Windows](055-windows.json) · [Linux](055-linux.json) · [Native checks](055-native.csv)

**Direct met all primary search gates.** It proved 60 of 60 migrations on each system. The previous fallback proved 57 on Windows and 58 on Linux. Direct used about 35% as many complete proposals on each. Both platforms used one physical machine. These are development results on compiler-generated adapters. They do not measure a coding agent.

## What changed

An old API sometimes produces the same answer at every initial test point. For example, `outage` is true on a short interval near the largest signed 64-bit integer. Guessing settings for the replacement from only false answers can waste the search budget. For such endpoints Direct asks for adjacent legal arguments at which the old program returns different answers. It tries up to two distinct ordered output pairs per numeric coordinate. A direct SMT query has at most 250 ms, within the overall budget. It runs only in the first fit. Replay every witness in the old program before using it. Inconclusive probes supply no answer. The ordinary proof obligations, publication checks, fallback on exhaustion and shared caps still apply.

The other methods are [the same as in 052](052-results.md). Default uses the portfolio solver for the same advisory questions. Early tries universal fitting immediately for apparently constant endpoints. Fallback is the dev32 search without these questions. Direct uses the low-level solver only to find examples. An advisory answer can never certify a migration.

## All jobs

Each line includes every assigned job, even a failed one. The p95 is per endpoint, time is cumulative and queries include unsuccessful probes. The same 240-job order ran once per system, while a separate GPU study was active.

| System | Method | Proved | Proposals | Seconds | Median ms | p95 ms | Queries | Old calls | Optional queries / unknown | Restarts |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Windows | Fallback | 57 | 414 | 60.533 | 161.84 | 6,392.38 | 3,182 | 5,610 | 0 / 0 | 12 |
| Windows | Early | 60 | 86 | 16.028 | 123.27 | 1,122.96 | 2,513 | 1,992 | 0 / 0 | 2 |
| Windows | Default | 59 | 201 | 43.538 | 118.45 | 4,583.33 | 2,789 | 3,950 | 60 / 6 | 3 |
| Windows | Direct | 60 | 145 | 15.471 | 116.13 | 675.05 | 2,690 | 3,141 | 64 / 2 | 2 |
| Linux | Fallback | 58 | 397 | 54.998 | 138.13 | 4,833.54 | 3,165 | 5,877 | 0 / 0 | 11 |
| Linux | Early | 60 | 88 | 14.441 | 107.05 | 761.42 | 2,514 | 2,003 | 0 / 0 | 2 |
| Linux | Default | 59 | 197 | 43.969 | 113.75 | 5,486.05 | 2,788 | 3,965 | 60 / 6 | 5 |
| Linux | Direct | 60 | 137 | 12.428 | 107.79 | 660.85 | 2,672 | 3,147 | 64 / 2 | 2 |

All three alternatives met the eligibility gates against fallback. Early used fewer proposals than Direct but took longer on both systems. The predeclared rule requires a secondary method to improve **both** measures on both systems to displace Direct. Keep Early as a control.

| Direct / fallback | Windows | Linux |
| --- | ---: | ---: |
| Proved difference in percentage points | +5.00 [0, 13.33] | +3.33 [0, 10.00] |
| Proposal ratio | 0.350 [0.168, 0.604] | 0.345 [0.173, 0.593] |
| Time ratio | 0.256 [0.129, 0.792] | 0.226 [0.115, 0.684] |
| p95 time ratio | 0.106 | 0.137 |
| Worst proposal ratio dropping any one project | 0.389 | 0.385 |
| Worst time ratio dropping any one project | 0.388 | 0.368 |

Intervals use 10,000 paired project bootstrap samples. The gain in completion rate remains uncertain. There were no lost solutions. Fallback timed out twice on `outage` on each system and exhausted the search on one layout of `countdown` on Windows. The worst time ratios omit `outage`. The worst proposal ratios omit `segment`. Even those omissions leave large savings.

## Where the change hurts

Each cell gives proofs out of 20, proposals, then cumulative seconds. The groups are fixed in the [case inventory](../bench/probe_cases.py).

| Group | Windows fallback | Windows direct | Linux fallback | Linux direct |
| --- | ---: | ---: | ---: | ---: |
| Sparse | 17 / 199 / 52.174 | 20 / 27 / 9.567 | 18 / 189 / 48.107 | 20 / 27 / 7.296 |
| Plateaus | 20 / 38 / 2.521 | 20 / 44 / 2.740 | 20 / 39 / 2.321 | 20 / 35 / 2.244 |
| Mixed | 20 / 177 / 5.838 | 20 / 74 / 3.164 | 20 / 169 / 4.570 | 20 / 75 / 2.888 |

Direct took longer on 21/60 individual Windows jobs and 16/60 Linux jobs. All four of its inconclusive probes occurred in `prefix`, a masked comparison with a shifted implementation. The largest slowdown by elapsed time on Windows was the reversed layout, 2.616 s versus 1.445 s. On Linux it was the named layout, 1.367 s versus 0.965 s. In the Windows plateau group, the named `level` fit increased from five to fourteen proposals. A later test could compare bit-aware probes with skipping an expensive question. No exception for those cases was added.

## Correctness

The evaluator checked 126 distinct original and proposed snapshots. For all 378 entry points, the interpreter and isolated native executable each matched 1,017,894 expected results in aggregate. The checker re-established the proofs and compared surviving bindings and the replacement against the old API. Three of the 240 jobs had a different completion status between systems. Another three produced different proved snapshots for `pairs`. For example the reversed Direct adapters used upper bounds 119 and 118. The domain admits only even inputs, so both implement the same contract. Distinct content IDs remain visible.

## Earlier successes

Run the selected method on both layouts of all 24 projects in each earlier inventory. Preserve the original admission identities. Both systems proved **all 96** and produced the same snapshots across systems. This is a regression check, outside the primary sample and bootstrap.

| Earlier work | Windows proposals / time | Linux proposals / time | Native entries | Inputs per execution path |
| --- | ---: | ---: | ---: | ---: |
| 046 · [Windows](055-046-windows.json) · [Linux](055-046-linux.json) · [native](055-046-native.csv) | 53 / 6.592 s | 53 / 5.936 s | 288 | 1,545,948 |
| 051 · [Windows](055-051-windows.json) · [Linux](055-051-linux.json) · [native](055-051-native.csv) | 62 / 8.477 s | 62 / 7.479 s | 288 | 2,441,772 |

The combined three checks cover 5,005,614 results on each execution path. Repeated inputs across programs contribute to that count. No mismatches were observed. The compiler intervention qualifies for integration under the registered rule. Its benefit is bounded to compatible single-call migrations with settings to infer. It does not show that prose requirements can be inferred from examples.

## Reproduce

From the repository root, recompute the comparisons from the public records. The additional harness options select only Direct on the earlier studies.

```sh
for id in 055 055-046 055-051; do
    python -m bench.defaults --study "$id" report "research/$id-windows.json" "research/$id-linux.json" "research/$id-native.csv"
done
```

For a new measurement, run the first command on both systems with separate empty output paths. Use the [isolated Linux evaluator](../eval/README.md) for the second command. Replace `055` by `055-046` or `055-051` to repeat the regression checks. Timeouts and solver models can vary even for the same source.

```sh
python -m bench.defaults --study 055 collect ../local.json
python3 -m bench.defaults --study 055 native ../windows.json ../linux.json ../native.csv
python3 -m bench.defaults --study 055 report ../windows.json ../linux.json ../native.csv
```

## Integration and the exact replay failure

Development version 0.1.0.dev34 uses Direct when `module retire --defaults` is requested. The ordinary retirement strategy is unchanged. See [the example](../examples/window.axm) and [the semantics](../spec/modules.md#infer-new-settings).

**Byte-identical replay failed on the even-slot example.** The first integration replay stopped at `pairs/reversed` on Linux. Subsequent diagnostics showed the solver can choose a lower bound of 111 as well as 112, and an upper bound of 118 or 119. In the first diagnostic pass the Windows reversed case produced 111 through 118. That snapshot had not occurred in the original comparison. This changes neither the original timings nor the reported status of any trial.

Check every lower bound from 110 to 113 and every upper bound from 117 to 120 in both layouts. The [interval census](055-intervals.csv) contains all 32 distinct source snapshots. Eight are equivalent and 24 are refuted, with every refutation replayed. Exactly 112, 114, 116 and 118 must match when the flag is true. The same four legal slots remain inside all four valid intervals. The interpreter and native code agreed on each of 24,576 additional results across the selected operation and both clients. This includes the actual 111 through 118 snapshot, `0d8de23aa1e83743a655ef63c26b415c34160f0f10e7a4b2234aac247a268e1a`.

In a separate run of the published diagnostic the shipped path proved 156/156 settings per system. On Windows 155 identities matched the measured trial. On Linux 154 matched. The remaining three were `pairs` variants. The diagnostic proved the recorded and produced graphs equivalent on **every binding** and checked 768 outputs per difference against the oracle. The earlier 046 and 051 replays had identical snapshots throughout.

The strict `replay` command still fails on any changed snapshot. The separate `diagnose` command reports both identities and reruns the proofs and oracle comparisons for changes. Preserve the actual output file to recover its precise identity. Searching again can produce another program.

```sh
python -m bench.probe_aliases research/055-intervals.csv
python3 -m bench.probe_aliases ../intervals.csv --collect
cmp ../intervals.csv research/055-intervals.csv
# On Linux use the Linux records. On Windows use the corresponding windows files.
for id in 055 055-046 055-051; do
    python -m bench.defaults --study "$id" diagnose "research/$id-linux.json"
done
```
