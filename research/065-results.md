# 065 · Whole orders can be safe when no chain of safe swaps reaches them

**16 December 2026 · Compiler development result** · [Design](065-design.md) · [Frozen cases](https://github.com/Bauda/Axiom/tree/62c7d1fe8b1d95f31605ecf268ad60ca23450c90) · [14,400 order labels](065-orders.csv) · [1,200 requests](065-answers.csv)

**Test a search over complete orders.** Of 1,200 precedence requests, 650 had a solution preserving output on every legal input in the independent finite model. Requiring each intermediate adjacent swap to be safe lost 414 requests across 66 of 120 programs. Allowing movement of whole blocks still lost 82. The primary condition required at least 60 extra requests and some gain in a stateful family. There were 21 gains across the two stateful families. The concentration in small, pointwise mappings matters for generalization.

| Family | Requests | Stable | Swap | Move | Block | Whole | Whole gain over Swap | Sources gaining / 24 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Bijection | 240 | 36 | 12 | 164 | 200 | 234 | 222 | 24 |
| Merge | 240 | 27 | 19 | 78 | 99 | 138 | 119 | 18 |
| Selection | 240 | 45 | 48 | 90 | 94 | 100 | 52 | 17 |
| History | 240 | 47 | 57 | 60 | 64 | 64 | 7 | 2 |
| Fold | 240 | 83 | 100 | 111 | 111 | 114 | 14 | 5 |
| **Total** | **1,200** | **238** | **236** | **503** | **568** | **650** | **414** | **66** |

Among feasible requests Stable found 36.6%, Swap 36.3%, Move 77.4% and Block 87.4%. Stable makes one direct proposal. It solved 50 requests that Swap missed and missed 48 that Swap solved. The other three controls explore their entire reachable component. Each intermediate edit can depend on the complete program context. There is no solver timeout or search budget in this reachability calculation.

## A small example

In `history_16`, after the common input map, the original order is `m0213 unique m2100 m0231 f2`. Each four-digit map lists the output for symbols 0, 1, 2 and 3. The filter `f2` drops 2. Require the filter before `m0213`. Only three orders implement the original behavior. In zero-based indices they are `01234`, `10234` and `14023`. The first two connect by one swap. The third is the only one satisfying the request. Getting there requires a larger edit. The Axiom product checker independently proved that change, retaining three continuation predicates. The finite reference labels were already frozen when we performed this diagnostic.

## Audit

Across all projects 939 orders were equivalent to their own source, including the 120 originals. Of the 13,461 unequal orders, 13,010 first differed on one input symbol, 405 on two and 46 on three. Every difference replayed in the Axiom interpreter. A separate transition check matched 177,108 complete executions across individual machine states. The paired traversal visited 17,630 states counting each comparison separately.

The 650 requests produced 440 distinct chosen revisions in 115 programs. The nearest solution required 1, 2, 3, 4, 5, 6, 7 or 8 inversions on 135, 151, 131, 111, 68, 17, 36 and 1 requests respectively. The 550 impossible requests remain in the denominator. The table exhausts a fixed four-symbol workload. Task overlap is substantial. These exact counts support a search design and do not estimate success on new software projects.

[Finite transition model](../bench/order_oracle.py) · [Enumeration and report](../bench/order_study.py) · [Tests](../tests/test_stage_orders.py)

```sh
python -m bench.order_cases research/065-programs.csv --check
python -m bench.order_study check research/065-orders.csv research/065-answers.csv
python -m unittest tests.test_stage_orders
```

Windows generated the tables. Linux under WSL2 recomputed every record and request from the source definitions. Both reports matched after normalizing line endings. Use `run` with two new paths to generate fresh tables. The cheaper `report` checks the stored differences and reconstructs the schedule choices from the labels. Use `check` to validate the equivalences too.
