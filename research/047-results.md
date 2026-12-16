# 047 · Naming the factors was more reliable

**16 December 2026 · Compiler development results.** [Protocol](047-design.md) · [Windows observations](047-windows.csv) · [Linux observations](047-linux.csv) · [External checks](047-native.csv)

The most reliable option here was to give a compound factor a fresh integer name and require equality to the original expression in the query for a violating input. This changes the solver's search, while the possible original inputs that violate the assertion stay the same. It resolved all 48 on both hosts. Verified factor ranges usually took much less time, but the original nonlinear fallback could not settle one Windows overflow within the 500 ms limit. No method returned an incorrect proof or refutation.

| Method | Correct Windows / Linux | Queries | Total seconds | Median ms | p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Direct | 38 / 40 | 147 / 149 | 6.909 / 6.475 | 58.30 / 49.02 | 515.50 / 505.04 |
| Named | 48 / 48 | 156 / 156 | 3.466 / 3.021 | 51.60 / 41.54 | 256.68 / 243.48 |
| Ranges | 47 / 48 | 156 / 156 | 1.680 / 0.872 | 19.43 / 14.03 | 61.66 / 48.90 |

Times and counts are Windows then Linux under WSL2 on the same host, with independent model work running. A solver may overrun a cooperative limit. All missing decisions were timeouts. Naming gained 20.83 points [0, 41.67] and 16.67 [0, 35.42] over direct. Its total time ratios were 0.502 [0.261, 1.356] and 0.467 [0.223, 1.405]. Naming also proved the original calibration case in 122 ms and 144 ms in two separate checks outside this comparison.

Ranges gained 18.75 points [0, 37.50] and 16.67 [0, 35.42] over direct. Against naming the quality differences were −2.08 [−6.25, 0] and 0 [0, 0], elapsed ratios 0.485 [0.252, 0.956] and 0.289 [0.188, 0.472]. Intervals resample the twelve groups, retaining all variants. The losses relative to direct were zero in both alternatives. These small groups do not establish a general quality advantage.

All 36 safe programs in the ranges experiment used checked bounds. Each of the 12 unsafe programs has a real overflow at permitted endpoints. The one unresolved case with ranges, `offset_3`, requires a new query after the product endpoints fail the initial safety test. The naming control found the error on both hosts. No candidate can use a timeout as proof. On Linux the interpreter, native guarded build and native optimized build each agreed with separate calculations on all 112,791 test inputs across the 36 safe programs. The aggregate count includes sampled wide values.

Following the decision rule, naming is the leading method. Before changing the release default we will test [the combination](048-design.md) on fresh cases and keep this entire matrix as a regression check. The experiment used dev27 with the proposed verifier changes. [Reproduction commands](048-results.md#reproduce) include all controls. The [following comparison](048-results.md) determined the shipped method.
