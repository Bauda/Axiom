# 023 · Can a cheap witness keep hard sequence proofs tractable?

**15 December 2026 · Development protocol.** [Compiler](../axiom/batch_verify.py) · [Generator](../bench/batch_fuzz.py) · [Controls](../bench/batch_proofs.py) · [Semantics](../spec/batches.md)

A filter following two XOR scans exceeded the 10-second solver deadline during native differential checks. Reproduce the smaller-budget diagnostic with `python -m bench.batch_proofs ../smoke.csv --collect --seed 231083 --programs 1`. Its sample contains one zero. Zero passes all its filters. A full mixed bit-vector and integer satisfiability query for filter feasibility spends work rediscovering a concrete survivor. A solver timeout blocks native builds even when the program is correct.

Use concrete execution for constructive evidence of nonemptiness and for disproving a user assertion on its sample. An example alone cannot certify universal safety. After proving a wire bound, retain it as a lemma for the output constraint on the same variable. When aliasing an unsigned bit-vector result of width at most 32 with an integer, include its inherent unsigned range explicitly. The source of that fact is the [unsigned conversion semantics](https://microsoft.github.io/z3guide/docs/theories/Bitvectors/). No assertion about a narrower target follows from it.

## Exploration

On Windows, seeds 231080 through 231179 at 4,096 records, 100 generated programs plus their negated output guarantees, 500 ms per verification. Sequential development sweeps resolved 129/200 originally, 191 with sample witnesses, 197 with the wire lemma and 200 with explicit conversion ranges. These were tuning cases. Timing and other system load changed between sweeps. An unsettled solver result is a failure to decide. It never allows an unchecked build.

## Separate prospective comparison

Freeze this revision. Generate 125 further programs from consecutive seeds starting at 281500. Each uses one of 25 ordered pairs of wire formats. There are five occurrences of each pair. The generator composes up to 14 stages including filtering, scans, stable grouping and reduction. Compare three cases per program.

1. The original safe program must prove.
2. A false output guarantee must refute with replay. The declared sample fails.
3. An inserted expression must refute with a replayed zero divisor. The sample passes. The faulty value is reached at a single nonzero input selected by the generator. Check the defect independently in the interpreter before admission.

Use a 500 ms verification budget on Windows. The harness shuffles seeds, variants and arms at seed 232417 and records every result in that order. Each invocation gets a fresh budget and engine. The wall time includes solver setup and all checks in verification. A solver interrupted at the deadline can finish returning control later. Parsing, source generation, external mutation tests and compilation are separate. Existing local inference may run concurrently. This trial assesses compiler responsiveness under development load.

| Arm | Changes from predecessor |
| --- | --- |
| plain | Ask the solver for every existential and universal check |
| example | Use sample survivors for filter existence and permit sample refutation of output assertions |
| retain | Add the just-proved wire range to the output guarantee query |
| typed | Explicitly bound fresh aliases of unsigned bit-vector results by u32 |

Compare the fraction resolved over all 375 cases in typed versus plain. Report paired gains and losses at every step, elapsed median and p95, solver calls, timeouts by kind and a percentile 95% interval resampling complete seed triples 10,000 times at seed 232417. Abort on any inconsistent result, acceptance of a defective program, unexpected refutation, missing evidence or solver error. The prediction is fewer timeouts. Reject the mechanism if the observed reduction is absent or if the correctness gate fails. Inspect any case that loses a previously available answer.

Separately check the interpreter and three native builds against independently composed sequence operations on one hundred development seeds. Include malformed input, truncation, upper limits, byte order, empty reductions, sorting and group-vector growth. Use GCC address and undefined behavior instrumentation on the **C parts only** on Linux. Windows covers the first 25 programs with MSVC. A mismatch stops the comparison and reports the seed, mode and a reduced example where available.

```sh
python -m bench.batch_proofs ../proofs.csv --collect
python -m bench.batch_proofs ../proofs.csv
python -m bench.batch_fuzz --programs 25 --records 4096
python3 -m bench.batch_fuzz --programs 100 --records 4096 --sanitize
```

These generators are public development checks. Their result cannot establish correctness for all source programs or model performance.
