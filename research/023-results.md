# 023 · Concrete witnesses and retained range facts

**15 December 2026 · Compiler development result.** [Frozen design](023-design.md) · [Revision cde76f5](https://github.com/Bauda/Axiom/tree/cde76f5c492e7485aad3c496d8da09509ada4323) · [1,500 observations](023-paired.csv) · [Recompute](../bench/batch_proofs.py)

The revised verifier decided **375 of 375** sequence checks within the 500 ms solver budget. The original strategy decided 281. The paired difference was **+25.1 percentage points [20.8, 29.6]** resampling 125 complete program families. The change is part of `axc batch verify` and every batch build. It reduced the work needed for a proof or counterexample. This experiment measured no change in coding model success.

## Paired observations

| Strategy | Legal proved | Bad guarantee refuted | Rare fault refuted | Median ms | p95 ms | Total seconds | Queries |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Solver alone | 98 | 58 | 125 | 22.076 | 579.417 | 65.055 | 2,683 |
| Add sample witnesses | 119 | 124 | 125 | 16.638 | 367.545 | 22.381 | 2,554 |
| Also retain wire fact | 122 | 121 | 125 | 15.280 | 222.342 | 18.923 | 2,554 |
| Also expose conversion range | 125 | 125 | 125 | 13.047 | 49.068 | 6.818 | 2,557 |

Every case column has denominator 125. Each missing decision was a timeout. No arm accepted a faulty program. Each detected fault reproduced in the checked evaluator. All four strategies found every single-value division by zero that passed the supplied sample. Those faults were near the beginning of each pipeline.

The sample supplied an inexpensive existential witness for filters. It also exposed the inverted output requirement directly in these generated mutations. This recovered 87 cases with no losses. The output lemma then gained four and lost four. The four lost cases occurred at the **first** output bound query, before adding the lemma. These were legal seed 281599 and bad-output seeds 281598, 281522 and 281619. Their prior elapsed times were 400–477 ms, close to the limit. The differences cannot be attributed to a later solver premise. Treat the independent benefit of retaining the wire fact as uncertain. The explicit u32 range of unsigned bit-vector results recovered the remaining seven cases. The final configuration lost no decisions against the original. The ordered comparisons leave interactions between the changes unresolved.

The overall reduction in elapsed verifier time was 89.5%. The query count fell by only 4.7%. Query difficulty, especially in the long tail, mattered more here than the raw count. Formula simplification and concrete execution were included in the clock. Solver cancellation can return after the requested deadline.

## Reproduce

```sh
python -m bench.batch_proofs research/023-paired.csv
python -m bench.batch_proofs ../replication.csv --collect
```

The measured host used x86-64 Windows, CPython 3.13.7 and Z3 4.15.4.0 with one verifier process. Local inference was active during this comparison. The clock describes a development session. The percentile interval includes variation over generator seeds, with three related cases kept together. It excludes machine, load and solver-version changes. No seed was excluded.

The false output mutations always contradict the sample. Their improvement overstates what sample-based refutation alone can do on a subtle regression. In the legal cases the output condition repeats the wire bound. The next test should include substantive guarantees unrelated to the wire format and faulty results that pass every supplied example.

## Native cross-check

On Windows x86-64 the first 25 generator seeds produced 510 complete native invocations across unoptimized guarded, optimized guarded and optimized proof-based builds. The invocations processed 614,925 valid input words in total and rejected malformed data as expected. The Linux x86-64 run of 100 seeds on WSL2 produced 2,040 invocations covering 2,459,700 valid input words, with GCC address and undefined behavior instrumentation on the C driver and helpers. Both runs had zero differences against the [reference evaluator](../axiom/batch_runtime.py) and [independent composition](../bench/batch_fuzz.py). Every deliberately false output requirement was rejected. The 25 Windows cases overlap the Linux set. These checks cover no proof of compiler equivalence and do not instrument the generated machine code.

```sh
python -m bench.batch_fuzz --programs 25 --records 4096
python3 -m bench.batch_fuzz --programs 100 --records 4096 --sanitize
```
