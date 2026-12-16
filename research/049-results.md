# 049 · Proving an outer operation independently of its numerators

**16 December 2026 · Compiler development results.** [Protocol](049-design.md) · [Cases](../bench/division_cases.py) · [Driver](../bench/division.py) · [Proof rule](../spec/scalars.md#pairs-of-divisions)

The independent check settled **48 of 48 new programs** on both systems in about one second per set. It recovered all 12 Windows and 11 Linux timeouts. Its largest gain was on signed expressions where recomputing the range from a nonlinear expression can take much longer than proving a stronger statement about completely arbitrary numerators. We adopted it in dev29.

## Why this is sound

In the [first failing program](048-results.md#wider-check-before-publication), let the value of the complex first numerator be any valid signed 64-bit integer. Dividing by two gives a value between −2⁶² and 2⁶² − 1. Adding any two such values fits. For the other program each remainder by three is between −2 and 2. A product fits even when the numerators have nothing in common.

The solver must rule out any violation of the proposed intervals on the machine domains. All the earlier path-sensitive checks still apply. The actual result feeds later operations and the contract. The rule cannot prove the expression `x / -2 + y / -2` in general. With both inputs at the signed minimum, both quotients equal 2⁶². We include this failure on four different paths and require the verifier to replay the overflow. The tests also substitute bad range estimates, hide a divide by zero in an inactive branch and check a failing postcondition.

## Paired experiment

[Windows data](049-windows.csv) · [Linux under WSL2 data](049-linux.csv)

Each cell lists Windows then Linux on the same host. We used the dev28 verifier with the experimental rule, Z3 4.15.4 and a 500 ms cooperative limit per new definition. Unrelated local inference was active. Time includes failed queries and can slightly exceed the requested cooperative limit. Every undecided outcome was a timeout. No incorrect decision occurred. The independent method proved all 36 safe cases, replayed all 12 overflows and discharged 92 intermediate guards using the rule on each system.

| Method | Correct of 48 | Queries | Total seconds | Median ms | p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Direct | 36 / 37 | 616 / 617 | 9.950 / 10.029 | 128.19 / 128.00 | 515.89 / 502.84 |
| Exact ranges | 44 / 42 | 556 / 554 | 4.316 / 5.412 | 31.72 / 27.12 | 512.29 / 501.73 |
| Independent | 48 / 48 | 560 / 560 | 1.021 / 0.941 | 21.37 / 20.49 | 31.21 / 28.60 |

The table below gives differences in correct decisions in percentage points and ratios of summed time. Brackets give paired 95% intervals from 10,000 resamples of twelve groups. Results describe these constructed examples. Both hosts share the hardware and test generator.

| Comparison | Windows points | Linux points | Windows time | Linux time |
| --- | ---: | ---: | ---: | ---: |
| Exact / direct | +16.67 [2.08, 31.25] | +10.42 [−4.17, 22.92] | 0.434 [0.177, 0.741] | 0.540 [0.303, 0.762] |
| Independent / direct | +25.00 [12.50, 39.58] | +22.92 [10.42, 37.50] | 0.103 [0.084, 0.143] | 0.094 [0.077, 0.133] |
| Independent / exact | +8.33 [0, 22.92] | +12.50 [2.08, 22.92] | 0.237 [0.139, 0.617] | 0.174 [0.118, 0.363] |

The exact variant also lost three previously correct decisions on each system. They were `spread_0`, `difference_0` and `difference_1` on Windows, and `spread_2`, `spread_3` and `branch_3` on Linux. Independent lost none.

The two original regressions were measured separately with a three-second allowance each. Direct timed out on both systems on both programs. Exact solved both in total times of 0.121 / 0.090 seconds and independent in 0.062 / 0.061 seconds.

## Native regression

The original 256-program generator run now proved every definition and made 444,438 comparisons. A second seed generated 512 programs with 889,170 comparisons. Zero unknown results and zero mismatches across guarded O0, guarded O3 and optimized O3 against the interpreter on Linux. Counts include input and precondition rejections, and multiple builds for each input. These tests exercise native guard elimination. They do not measure throughput or agent success.

## Reproduce

Run the following on the revision introducing this note. Use a fresh path for collection on each host. The report checks identities, schedule, expected outcomes and every emitted witness. The first six rows are the old regressions.

```sh
python -m bench.division report research/049-windows.csv
python -m bench.division report research/049-linux.csv
python -m bench.division collect ../division.csv
python -m unittest discover -s tests -p test_division.py -v
python3 -m bench.differential --programs 256 --seed 480529 --inputs 512
python3 -m bench.differential --programs 512 --seed 490511 --inputs 512
```
