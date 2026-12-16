# 042 · Check a changed helper once and follow its callers

**16 December 2026 · Development result.** [Protocol](042-design.md) · [Windows](042-windows.csv) · [Linux](042-linux.csv) · [Native checks](042-native.csv) · [Comparator](../axiom/module_relation.py)

On 108 small module changes, expanding every call within the budget settled 68 on Linux and 67 on Windows. The caller-based comparator settled **108 on each host**. It proved the 72 cases with identical entry results and replayed all 36 behavior changes. Across the two environments and methods, no completed decision disagreed with the independent oracle.

## What the proof uses

A changed helper that returns a byte can still satisfy the same loose guarantee. Use the actual verified implementations to ask whether they can disagree. When a helper changes, test its distinguishing input on the caller if types and the caller's precondition allow it. Only a disagreement in the actual executions can refute the caller. If replay fails, symbolically compare at the caller. A client may supply a restricted input or neutralize a difference before returning. Once the observed values agree for every allowed input at that boundary, enclosing code with the same structure can rely on equality.

This is a restricted application of [regression verification](https://ofers.dds.technion.ac.il/publications/dac09.pdf). It assumes verified, pure, terminating code and consistent linked identities. Read [the precise scope](../spec/modules.md#entry-equivalence) before applying it. Changing a signature or needing to expand a recursive group can prevent a decision.

## Coverage, work and time

Paired improvements were **+37.04 points [33.33, 42.59]** on Linux and **+37.96 [33.33, 44.44]** on Windows. These are 10,000 paired resamples of twelve whole calculation families. There were no losses. The two environments share hardware and the same generated programs. This is a test of the comparator, with no inference used to solve the tasks.

| Environment and method | Resolved | Time s | Median / p95 ms | Calls expanded | Queries | Entry differences |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Linux expansion | 68 | 69.608 | 72.36 / 2,040.44 | 76,440 | 72 | 23 |
| Linux callers | 108 | 2.682 | 7.05 / 156.12 | 360 | 144 | 36 |
| Windows expansion | 67 | 81.302 | 90.39 / 2,593.29 | 76,440 | 72 | 23 |
| Windows callers | 108 | 3.730 | 8.58 / 204.08 | 360 | 144 | 36 |

Fresh verification of both inputs to each pair cost another 4.525 s on Linux and 5.758 s on Windows, 2,061 solver queries in each environment. That common work was done once per pair before timing the two relation methods. The CLI repeats it for each invocation. Times reflect development load with other inference running. They are separate from compiled program timing.

Direct expansion was faster at depth zero (Linux median 3.75 vs 5.60 ms, Windows 4.54 vs 6.86 ms). At depth four, queries over terms combining bit operations and integer arithmetic timed out four times on Linux and five times on Windows. At depth eleven all 36 direct runs exhausted the 2,048-call bound. Caller analysis completed all of them with median 9.83 ms on Linux and 12.13 ms on Windows. Solver calls increased because it reached more decisions and tested helper differences before masked entry results.

The fixture uses different argument expressions at every fork, defeating exact symbolic memoization in this experiment. Each host visited 780,029 expression nodes under direct expansion versus 3,240 with caller analysis. Caller analysis established 360 matches by congruence, attempted 288 concrete replays including helper tests and successfully transferred a difference to a caller 180 times. None of those counts is a model pass rate.

## External checks and reproduction

The [independent table](../bench/equiv_cases.py) computes the selected index from the number of layers and a modular distance. It never uses the compiler to compute expected answers. For every program occurrence, fresh native code on Linux ran in the isolated judge and the interpreter ran the same twelve admitted inputs. All 2,592 outputs on each path agreed, with observations for 216 program occurrences. Variants reuse some original documents. This checks finite behavior on these fixtures. It does not prove compiler correctness in general.

The [design revision](https://github.com/Bauda/Axiom/commit/976094c5943df5bdbdce30f3a6bdc94f9040a55f) preceded implementation. Use the revision introducing this note with the verification and native extras. Measurements used the comparator on dev24 before exposing the command as dev25. The external runner requires [Linux isolation](../eval/README.md).

```sh
python3 -m bench.equivalence report research/042-linux.csv research/042-native.csv
python3 -m bench.equivalence report research/042-windows.csv research/042-native.csv
python3 -m bench.equivalence compare ../comparisons.csv
python3 -m bench.equivalence native ../executions.csv
python3 -m bench.equivalence report ../comparisons.csv ../executions.csv
python3 -m unittest discover -s tests -p test_module_relation.py -v
axc docs get recipe.equivalence
axc module compare examples/parcel.axm examples/parcel-refactor.axm
```

The implementation meets the local adoption criteria. The next question is whether these checks make it possible to synthesize a replacement for a retired dependency from its prior implementation, without writing a complete new contract.
