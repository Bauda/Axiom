# 052 · Advisory probes on known sparse migrations

**16 December 2026** · [Protocol](052-design.md) · [Code](https://github.com/Bauda/Axiom/tree/1ea03543f986e32f6a7cffab2ac6125e30a217e8) · [Windows observations](052-windows.json) · [Linux observations](052-linux.json) · [External checks](052-native.csv)

**Advance direct SMT probes to a new study.** The method found every migration in this replay and used about a quarter as many complete proposals as dev32 on both systems. Removing one difficult application nearly erased the Windows time advantage. Retain the shipped method pending a fresh comparison.

## Known fixtures

Reuse all 24 [051 projects](051-results.md) in both layouts. Each method gets the same budget. Run the 192 jobs on each system in the same shuffled order, seed 520701, with CPython 3.13 on Windows and CPython 3.12 under WSL2. An independent local model study ran concurrently on the GPU. The CPU served that study's brief tool requests. Times include all failures. This is a selection experiment on known cases, with no confirmatory inference.

| Host and method | Solved | Total s | Median ms | p95 ms | Proposals | Old calls | Solver calls | Advisory queries | Inconclusive probes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Windows fallback | 48/48 | 21.908 | 181.8 | 671.8 | 281 | 4,762 | 2,572 | 0 | 0 |
| Windows early | 48/48 | 13.595 | 150.1 | 586.1 | 52 | 2,127 | 2,046 | 0 | 0 |
| Windows default | 48/48 | 23.755 | 149.4 | 603.9 | 99 | 4,110 | 2,195 | 52 | 4 |
| Windows direct | 48/48 | 11.194 | 150.6 | 730.4 | 64 | 3,572 | 2,116 | 54 | 2 |
| Linux fallback | 47/48 | 25.462 | 151.6 | 1,287.2 | 257 | 4,839 | 2,506 | 0 | 0 |
| Linux early | 48/48 | 12.809 | 142.5 | 656.0 | 54 | 2,328 | 2,056 | 0 | 0 |
| Linux default | 48/48 | 20.717 | 126.9 | 1,455.1 | 102 | 4,096 | 2,200 | 52 | 4 |
| Linux direct | 48/48 | 8.051 | 123.9 | 550.7 | 63 | 3,477 | 2,115 | 54 | 2 |

Fallback is the existing boundary search with one quantified retry. Early attempts universal fitting first on a constant initial sample. Default and direct query neighboring inputs only on such samples. Direct uses the SMT tactic exclusively on these optional questions. Every accepted adapter still goes through ordinary independent proof and project comparison. Inconclusive probes supply no information. For example, both Windows probes that failed to resolve were on the two layouts of `marker`. Those edits still succeeded.

Fallback timed out on the reversed Linux `archive` job. This is a new failure relative to its 051 run. The other 191 results on the two systems agreed on status and every shared solution had the same snapshot. The external checker exercised 294 entries from 98 snapshots, with 2,466,396 input checks in each of the interpreter and isolated executable. No mismatch was observed.

## Sensitivity

| Excluding both layouts of archive | Fallback s | Early s | Default s | Direct s | Direct proposals / fallback |
| --- | ---: | ---: | ---: | ---: | ---: |
| Windows | 10.085 | 8.786 | 8.395 | 9.797 | 62 / 246 |
| Linux | 9.701 | 11.619 | 8.549 | 6.974 | 61 / 225 |

All methods completed the remaining 46 cases on each host. Windows direct p95 was higher on the complete sample and lower on this subset. The aggregate time ratios to fallback were 0.511 on Windows and 0.316 on Linux. Project resampling on the full sample gives descriptive 95% ranges of [0.242, 1.402] and [0.153, 0.799]. The corresponding proposal ratios were 0.228 [0.143, 0.429] and 0.245 [0.153, 0.465]. Time on the full sample is especially sensitive to a rare timeout.

All three alternatives met the eligibility rule. Early had the fewest proposals and old evaluations. Its combined time was 26.404 s, outside the 10% preference band around direct at 19.245 s. The next comparison needs both ordinary and sparse contracts, with separate accounting for unusually expensive projects and an explicit tail-latency check. Keep early as a serious control.

## Reproduce

Run the first command on each system with separate fresh output names. Run the external checker on Linux with the [isolated evaluator](../eval/README.md). The last command requires only the public rows.

```sh
python -m bench.defaults --study 052 collect ../local.json
python3 -m bench.defaults --study 052 native ../windows.json ../linux.json ../native.csv
python -m bench.defaults --study 052 report research/052-windows.json research/052-linux.json research/052-native.csv
```

The public reports for 046, 051 and the earlier-project replay also reproduced byte for byte with this version of the harness.
