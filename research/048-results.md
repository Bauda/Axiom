# 048 · Check both factor values together

**16 December 2026 · Compiler development results.** [Protocol](048-design.md) · [Initial study](047-results.md) · [Verifier](../axiom/verify.py) · [Semantics](../spec/scalars.md#products)

We adopted an interval proof with a separate search for reachable overflowing endpoints, then an exact named-factor fallback. The selected method settled **48/48 on each system** and all 48 prior cases in a separate replay on each. It used 24% of naming time on Windows and 17% on Linux in the new comparison. The compiler's multiplication and program outputs are unchanged.

## Why reachability matters

Consider `x * (31 - x)` with byte input from 0 to 31. Both factors range from 0 to 31. The corner `31 * 31` overflows, yet no input reaches it. The exact maximum is 240. Changing 31 to 32 makes 16 a real failing input. An unreachable corner gives no answer in either case. The exact query is still needed. The [follow-up cases](../bench/product_follow.py) also include disabled branches, division, two compound factors and signed limits. Endpoint guesses can be wrong. The solver must establish the bounds of actual operands before using the rectangle to certify safety. It must exhibit an actual input before any refutation can be replayed.

## All outcomes

Values are Windows then Linux under WSL2. Each method used a 500 ms cooperative limit per definition on the same host during unrelated local inference. We used the dev27 compiler with the proposed proof changes and Z3 4.15.4. The selected verifier is distributed in dev28.

| Method | Correct | Queries | Total seconds | Median ms | p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Named factors | 46 / 47 | 182 / 183 | 8.122 / 7.357 | 94.17 / 78.46 | 459.31 / 392.47 |
| Range proof and named fallback | 48 / 48 | 184 / 184 | 4.321 / 4.063 | 30.55 / 22.60 | 362.52 / 367.17 |
| Range proof, corners and named fallback | 48 / 48 | 192 / 192 | 1.946 / 1.265 | 24.19 / 17.90 | 50.19 / 39.88 |

[Windows rows](048-windows.csv) · [Linux rows](048-linux.csv) · [Interpreter and isolated native checks](048-native.csv)

Both new methods gained 4.17 points [0, 10.42] and 2.08 [0, 6.25] over naming. No correct decisions were lost. Unresolved cases were timeouts for `insets_1` on both hosts and `complement_1` on Windows. The quality intervals include zero. Combined time relative to naming was 0.532 [0.401, 0.693] and 0.552 [0.424, 0.694]. Adding corner tests moved the ratios to 0.240 [0.104, 0.491] and 0.172 [0.083, 0.344]. Relative to the combination without corner tests, the selected method used 0.450 [0.219, 0.753] and 0.311 [0.164, 0.542]. These are paired 95% intervals from 10,000 resamples of twelve groups. They are conditional on this development set.

In each host's corner run, range proofs covered 20 of the 24 safe programs. Of the remaining 28 queries for reachable endpoint pairs, 20 supplied replayed overflows. Exact checks settled four valid and four invalid residual cases. The additional eight fallback queries cost less overall than solving all the unsafe products as general nonlinear inequalities. All 81,350 inputs on the 24 safe programs agreed with separate calculations in the interpreter and both native modes. The largest domains were sampled. Other domains include exhaustive checks.

The selected method also passed all 48 earlier decisions including the missed `offset_3` overflow, taking [0.560 s on Windows](048-replay-win.csv) and [0.427 s on Linux](048-replay-lin.csv). These are separate regression checks. Tests also cover erroneous factor suggestions, signed extrema, guard order, false postconditions, vacuity and all 8,281 pairs of integer intervals with endpoints between −6 and 6.

## Wider check before publication

Repeating both native checks with the integrated dev28 verifier reproduced both execution files exactly. The 96 proof outcomes at the ordinary three-second limit matched the specified answers on both hosts. Rechecking all 24 migration projects and known replacements in both layouts now passed on both hosts, including the original width case.

A broader Linux check with `python3 -m bench.differential --programs 256 --seed 480529 --inputs 512` returned an incomplete result. There were zero mismatches in 440,766 executed comparisons, but two of the 256 generated definitions timed out. Both were signed 64-bit expressions. The first exhausted verification on the final addition, the second on the outer multiplication. Both timeouts reproduced separately on Windows. The generated inputs therefore did not pass the release check at this revision.

```text
def f x:i64 y:i64 -> i64 effects pure body add div max mul mod x 9 mod y 9 y 2 div y 2
def f x:i64 y:i64 -> i64 effects pure body mul mod mod mul mod x 13 mod y 13 10 3 mod y 3
```

## Reproduce

Use the [program generator for 047](../bench/product_cases.py), [the 048 extension](../bench/product_follow.py) and [the driver](../bench/products.py) at the revision introducing this note. Start with the checked tables.

```sh
python -m bench.products report research/047-windows.csv research/047-linux.csv research/047-native.csv
python -m bench.products --study 048 report research/048-windows.csv research/048-linux.csv research/048-native.csv
python -m bench.products --study replay report research/048-replay-win.csv research/048-replay-lin.csv research/047-native.csv
python -m unittest discover -s tests -p test_products.py -v
```

For fresh timings use an unused output path per system. Run native validation under the [Linux judge](../eval/README.md). Preserve all statuses even if resource limits give different decisions. The new driver selects the historical queries using explicit experiment controls and records additional endpoint counters. Native rechecks use the installed verifier. The initial 047 execution table was collected with the range prototype before adding the endpoint test.

```sh
python -m bench.products collect ../initial.csv
python -m bench.products --study 048 collect ../follow.csv
python -m bench.products --study replay collect ../prior.csv
python3 -m bench.products native ../initial-native.csv
python3 -m bench.products --study 048 native ../follow-native.csv
```
