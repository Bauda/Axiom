# 041 · Keeping the input that reaches a rule also helps explain its failure

**16 December 2026 · Development result.** [Protocol](041-design.md) · [Full tables and uncertainty](041-tables.md) · [Windows observations](041-windows.csv) · [Linux observations](041-linux.csv) · [Implementation](../axiom/flow_witness.py)

The fast witness made a useful second test case. Combining the lookup from [040](040-results.md) with one replay attempt resolved **137/137** complete verification jobs on each host. The unmodified policy resolved 124 on Windows and 130 on Linux. All completed decisions in all five methods matched the expected result. The misses were timeouts.

## What changed

For a guard such as `((mask >> province) & 1) == 1`, the solver often needs an example satisfying both an integer condition and an operation on words. First substitute a lookup on 0, 1, 2 and 3 for a small number of integer-to-word conversions. A serial number outside those expressions can still be large. Check the returned assignment against the original expression with all its assumptions. An unsuccessful restricted search falls back to the full query. This gives an example of a rule being possible. It says nothing about whether the resulting state is correct.

Retain that one assignment until checking the rule's postcondition. If it violates the exact symbolic assertion, execute the original transition on those inputs and rows. Only an interpreter failure at the identical path for the same reason permits an early refutation. Otherwise continue with the full solver. The verifier still checks every universal obligation before granting a proof.

## Comparisons

Each time ratio is lookup with reuse divided by the control, including all verification work and charging at least 1,600 ms for a timeout. Brackets give 95% intervals over 10,000 paired resamples of whole source programs, leaving repeated measurements together. The Windows host and Linux under WSL2 share hardware. These checks ran during local inference. Separate service regression checks and ordinary development tests overlapped part of the Windows work.

| Alert group | Direct | Bound with reuse | Lookup with reuse | Ratio to direct | Ratio to bound with reuse |
| --- | ---: | ---: | ---: | ---: | ---: |
| Windows | 56.893 s | 29.405 s | 21.715 s | 0.382 [0.348, 0.415] | 0.738 [0.688, 0.788] |
| Linux | 41.181 s | 23.655 s | 19.273 s | 0.468 [0.427, 0.514] | 0.815 [0.798, 0.832] |

The twelve alert programs were checked five times each. The 535 relevant small probes per host all gave valid witnesses. Reusing an assignment has a modest cost here. These are valid programs with no false postconditions. Compared to lookup without reuse, elapsed ratios were 1.013 [0.987, 1.043] on Windows and 1.010 [0.999, 1.020] on Linux.

The 72 new cases each have a large serial field. Twenty-four programs are valid. The remainder include twelve vacuous selections, twelve invalid shifts, twelve false postconditions that every matching input exposes, and twelve false postconditions with only one failing combination. Each host confirmed 48/84 preliminary probes with the combined method. The remaining 36 used the full query. The saved input exposed all twelve common errors. All twelve rare errors on each host required and received full checks with concrete replay. The combined time ratios to direct were 0.089 [0.050, 0.173] on Windows and 0.172 [0.067, 0.413] on Linux. These cases intentionally stress this solver boundary.

In the original failing case, 400717, the combined method caught the incorrect postcondition in all five repeats per host, with median 7.90 ms on Windows and 7.47 ms on Linux. The direct method timed out once and twice respectively. Lookup alone timed out once on Windows. The successful replay avoids asking a second solver to rediscover the example. There is only one program in this regression group.

## Application and scope

All 20 service menus, encompassing 120 choices, matched [039](039-services.csv) in size, exact order and position of the correct answer. Replacing the regional screen with full verification gave exactly the same choices. Both the [original lookup](040-services.csv) and [the method with reuse](041-services.csv) passed those checks using the 039 search budgets. These are calibration cases on two larger applications. Service timings are secondary, with other activity present during the runs.

Use the revised search for flow rule feasibility and regional filters. The shortcut for demonstrating a false postcondition applies to ordinary flow verification. No solver witness can validate a postcondition by example or bypass the ordinary native build checks. The change addresses a specific compiler problem and does not measure program runtime or model success. The regression test for 400717 and negative probes are in [the suite](../tests/test_flow_witness.py).

## Reproduction

The correction was specified at [e4ff6d3](https://github.com/Bauda/Axiom/commit/e4ff6d3b545a0e71d7f718d41d08b970684b55b2). Measurements used the revised verification code on dev23 before its integration as dev24. Use the commit introducing this report and the verification extra. Run collection separately on the two systems. Results can vary with CPU load, solver order and deadlines. The recorded reports for all 2,162 jobs reproduced on both systems.

```sh
python -m bench.witness_table --check
python -m bench.flow_witness research/041-linux.csv --reuse
python -m bench.flow_witness ../fresh.csv --reuse --collect
python -m bench.relative services ../service.csv
python -m bench.witness_table --services ../service.csv
python -m unittest discover -s tests -p test_flow_witness.py -v
```
