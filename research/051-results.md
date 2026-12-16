# 051 · A second search recovers rare windows

**16 December 2026 · Compiler development results.** [Protocol](051-design.md) · [Frozen projects](../bench/window_cases.py) · [Controls](../bench/window_controls.py) · [Implementation](../axiom/defaults.py) · [Semantics](../spec/modules.md#infer-new-settings)

The most reliable method was a simple sequence. Fit a new call using observed behavior. When this runs out of observations or choices, try once to find literal arguments valid across **all** admitted old inputs. The restart shares the remaining time and proposal budget with the first search. Both passes require the final adapter and every surviving caller to pass fresh verification and comparison. This is now the behavior of `axc module retire ... --defaults` in dev32.

## Decision

The proposed neighbor search **missed its primary quality threshold**. It completed six more migrations than bisection on Windows and five more on Linux. Both paired intervals include zero. It needed far fewer evaluations of the old program, but a single signed example dominated total cost on Windows.

The sequential control completed **48/48 on each system**, against 40/48 with bisection and 43/48 with quantification from the start. The difference over the previous method was +16.67 percentage points [4.17, 33.33] in both runs. Total time increased by 7.6% and 5.8%. We selected the quality leader after comparing six methods. This secondary contrast is exploratory. For quality against quantification alone, the interval reaches zero. The two systems share hardware and the same projects. No result here measures a language model.

## Measurements

[Windows](051-windows.json) · [Linux under WSL2](051-linux.json) · [Independent execution](051-native.csv)

Each cell lists Windows then Linux on the same host. We used the dev31 compiler with the proposed strategies, Z3 4.15.4, both library orderings for each of 24 projects and a twelve-second cooperative migration budget. An unrelated local model was active. Time includes failed work, initial checks, fitting, final verification and comparison. It excludes file installation.

| Method | Complete of 48 | Seconds | Median ms | p95 ms | Queries | Proposals | Replayed differences |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Edges | 41 / 42 | 15.057 / 12.358 | 225 / 160 | 1,061 / 1,027 | 1,875 / 1,880 | 244 / 228 | 203 / 186 |
| Boundary | 40 / 40 | 27.137 / 17.580 | 195 / 178 | 929 / 487 | 2,342 / 2,340 | 257 / 258 | 217 / 218 |
| Quantified | 43 / 43 | 19.828 / 17.770 | 199 / 164 | 1,723 / 1,518 | 1,931 / 1,931 | 43 / 43 | 0 / 0 |
| Fallback | 48 / 48 | 29.211 / 18.604 | 221 / 183 | 1,270 / 762 | 2,604 / 2,534 | 294 / 262 | 246 / 214 |
| Missing | 46 / 45 | 16.889 / 28.780 | 187 / 158 | 341 / 298 | 2,158 / 2,116 | 113 / 102 | 67 / 56 |
| Adjacent | 46 / 45 | 35.012 / 18.235 | 205 / 169 | 802 / 763 | 2,202 / 2,197 | 98 / 109 | 51 / 64 |

One proposal is a complete candidate subject to full-domain comparison. Queries include all solver work. The edges control also examined 67,610 / 62,018 explicit assignments. Retained counts below sum each attempt's maximum retained examples. Old calls include extra probes. An advisory query can remain unresolved without preventing ordinary fitting. Quantification alone had 13 / 12 inconclusive fit queries. Its example and final proof checks still apply.

| Method | Retained | Old calls | Extra probes | Probe queries | Inconclusive probes | Restarts |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Edges | 514 / 501 | 4,894 / 4,944 | 4,483 / 4,550 | 0 / 0 | 0 / 0 | 0 / 0 |
| Boundary | 541 / 537 | 4,670 / 4,662 | 4,245 / 4,236 | 0 / 0 | 0 / 0 | 0 / 0 |
| Quantified | 208 / 208 | 208 / 208 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Fallback | 562 / 537 | 4,889 / 4,827 | 4,398 / 4,379 | 0 / 0 | 0 / 0 | 9 / 6 |
| Missing | 429 / 411 | 5,158 / 4,940 | 4,883 / 4,676 | 26 / 26 | 0 / 0 | 0 / 0 |
| Adjacent | 418 / 434 | 419 / 437 | 160 / 165 | 107 / 108 | 5 / 4 | 0 / 0 |

## Paired comparisons

Intervals use 10,000 paired project bootstrap resamples with both layouts kept together. Quality is in percentage points. Time and proposal ratios divide the total for the first method by the total for the second. Run the report below for all fifteen pairs on each system.

| Comparison | System | Points | Time ratio | Proposal ratio |
| --- | --- | ---: | ---: | ---: |
| Adjacent / boundary | Windows | +12.50 [0, 25.00] | 1.290 [0.802, 1.465] | 0.381 [0.196, 0.688] |
| Adjacent / boundary | Linux | +10.42 [−2.08, 25.00] | 1.037 [0.887, 1.235] | 0.422 [0.198, 0.772] |
| Adjacent / edges | Windows | +10.42 [−4.17, 27.08] | 2.325 [0.681, 5.064] | 0.402 [0.179, 0.968] |
| Adjacent / edges | Linux | +6.25 [−10.42, 22.92] | 1.476 [0.729, 2.408] | 0.478 [0.191, 1.183] |
| Adjacent / quantified | Windows | +6.25 [−8.33, 20.83] | 1.766 [0.450, 4.985] | 2.279 [1.272, 4.000] |
| Adjacent / quantified | Linux | +4.17 [−10.42, 18.75] | 1.026 [0.425, 2.414] | 2.535 [1.244, 4.684] |
| Adjacent / missing | Windows | 0 [−12.50, 12.50] | 2.073 [1.110, 2.563] | 0.867 [0.399, 1.542] |
| Adjacent / missing | Linux | 0 [−8.33, 10.42] | 0.634 [0.474, 1.484] | 1.069 [0.406, 2.415] |
| Adjacent / fallback | Windows | −4.17 [−12.50, 0] | 1.199 [0.682, 1.424] | 0.333 [0.171, 0.596] |
| Adjacent / fallback | Linux | −6.25 [−16.67, 0] | 0.980 [0.778, 1.079] | 0.416 [0.190, 0.793] |
| Fallback / boundary | Windows | +16.67 [4.17, 33.33] | 1.076 [1.008, 1.318] | 1.144 [1.037, 1.411] |
| Fallback / boundary | Linux | +16.67 [4.17, 33.33] | 1.058 [0.978, 1.277] | 1.016 [0.956, 1.072] |
| Fallback / quantified | Windows | +10.42 [0, 22.92] | 1.473 [0.538, 3.628] | 6.837 [3.837, 10.182] |
| Fallback / quantified | Linux | +10.42 [0, 22.92] | 1.047 [0.452, 2.397] | 6.093 [3.311, 9.381] |

## Failure analysis

* Boundary missed both layouts of `calendar`, `preroll`, `archive` and `audit` on both hosts. Fallback completed all of them. It restarted on both layouts of `calendar`, `preroll` and `audit`, plus `archive` and `zone/named` on Windows. The number of restarts can differ from the separate control's failures because the solver can supply different witnesses.
* Edges missed both layouts of `preroll` and `calendar`, plus `premium/reversed` everywhere. It also missed both `audit` layouts on Windows and `premium/named` on Linux. Quantified missed both layouts of `lag` and `batching` and the named layout of `marker` on both systems.
* On both systems missing failed both layouts of `preroll` and adjacent failed both layouts of `archive`. On Linux missing also failed `archive/named`, and adjacent failed `alignment/reversed`. On Windows the two `archive` jobs alone took 23.55 of the 35.01 seconds for adjacent. We isolated an advisory query there which exhausted 250 ms with the default solver. Trying Z3's direct SMT tactic once returned a valid changing neighbor in roughly 2 ms. This exploratory observation warrants a separate test. We did not change any captured search.
* Five jobs changed status across systems. One further snapshot changed on `standby/named` with adjacent. The two Boolean arguments to inequality can exchange places. Both versions agreed with the independent oracle.

## Verification and adoption

The new study covered 99 distinct program snapshots and 297 entry programs. All 2,478,732 inputs on each path agreed with the independent formulas in both the interpreter and isolated Linux executables. The [earlier set](046-results.md) received a separate [Windows](051-prior-windows.json) and [Linux](051-prior-linux.json) run and [native recheck](051-prior-native.csv). The sequential method preserved all 46 earlier successful snapshot identities and recovered both layouts of `duty`. Both runs took 99 proposals, 2,215 queries and two restarts. Elapsed time was 8.247 / 6.855 seconds. Another 96 snapshots and 288 entry programs agreed on all 1,545,948 inputs per path. Every output passed the independent scope audit. No failed migration left a destination file.

After integration, the public command path reproduced every fallback snapshot on each host. The digest of the 48 new snapshots in replay order under `051-replay` is `ac606c52cb028614cd91b56378d93595781c64e2f51f3e8f2561a160a240e7e7`. The 48 earlier snapshots in the new replay order under `046-replay` have digest `dbaff2c4e6ecd7df979bf1e70a02b20346c9266de8651e46b09457fb09918563`. The original 046 analysis also reproduced byte for byte, using its original boundary control.

## Reproduce

Use the revision introducing this note and the [judge prerequisites](../eval/README.md) for executable checks. The first four commands reanalyze the public records and exercise the selected implementation. Timeouts, query counts and concrete witnesses can vary. For a fresh measurement collect once in each environment, then check every distinct output on Linux. Repeat the last three commands with `051-prior` for the older projects, using new paths.

```sh
python -m bench.defaults --study 051 report research/051-windows.json research/051-linux.json research/051-native.csv
python -m bench.defaults --study 051-prior report research/051-prior-windows.json research/051-prior-linux.json research/051-prior-native.csv
python -m bench.defaults --study 051 replay research/051-linux.json
python -m bench.defaults --study 051-prior replay research/051-prior-linux.json

python -m bench.defaults --study 051 collect ../HOST.json
python3 -m bench.defaults --study 051 native ../windows.json ../linux.json ../entries.csv
python3 -m bench.defaults --study 051 report ../windows.json ../linux.json ../entries.csv
```
