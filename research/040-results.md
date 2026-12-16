# 040 · A faster search for a witness missed one diagnosis

**16 December 2026 · Development result.** [Protocol](040-design.md) · [Windows observations](040-windows.csv) · [Linux observations](040-linux.csv) · [Correction to test](041-design.md)

The small lookup table made the alert checker faster. It also missed a false postcondition within the time budget on one Windows case that the simple bound resolved. **Do not adopt the lookup on its own.** There were zero wrong decisions among the completed checks. No timeout authorized a build.

## Rule feasibility

A rule must apply to at least one valid event and set of invariant rows. Some guards combine large integer arithmetic with a test on a bit of an input. An input may be small even when a timestamp elsewhere needs the full word. First limit the values being converted to bits to 0–3. The bound control simply adds this restriction. Lookup replaces conversions with a four-entry table and checks a proposed model against the unchanged entire formula. In both cases failure triggers the ordinary full query. Universal obligations still go to the full solver.

The groups share the exact same schedule on both hosts. Each alert group has six repeats for the original and eleven distinct proposals, with their ordered identities verified against 039. Each generated group has one check each for 60 programs. A completed check is an expected proof or a correct rejection. A concrete error must replay. Columns after the elapsed times give solver calls and the number of confirmed preliminary witnesses over attempts.

| Host and group | Method | Completed | Total s | Median / p95 ms | Calls | Preliminary |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Windows alerts | Direct | 64/72 | 66.909 | 810 / 1,609 | 5,192 | — |
| | Bound | 72/72 | 33.583 | 443 / 553 | 5,474 | 1,006/1,008 |
| | Lookup | 72/72 | 25.907 | 348 / 449 | 5,472 | 642/642 |
| Linux alerts | Direct | 68/72 | 54.699 | 645 / 1,492 | 5,322 | — |
| | Bound | 72/72 | 28.501 | 386 / 426 | 5,473 | 1,007/1,008 |
| | Lookup | 72/72 | 22.749 | 313 / 336 | 5,472 | 642/642 |
| Windows generated | Direct | 56/60 | 13.207 | 34 / 1,609 | 190 | — |
| | Bound | 60/60 | 2.900 | 23 / 128 | 228 | 36/72 |
| | Lookup | 59/60 | 3.815 | 12 / 103 | 228 | 36/72 |
| Linux generated | Direct | 58/60 | 8.541 | 25 / 496 | 190 | — |
| | Bound | 59/60 | 5.472 | 20 / 488 | 228 | 36/72 |
| | Lookup | 59/60 | 3.286 | 12 / 84 | 228 | 36/72 |

## Uncertainty and failure

| Total time ratio | Lookup / direct | Lookup / bound |
| --- | ---: | ---: |
| Windows alerts | 0.387 [0.352, 0.429] | 0.771 [0.742, 0.799] |
| Linux alerts | 0.416 [0.386, 0.451] | 0.798 [0.758, 0.828] |
| Windows generated | 0.289 [0.110, 0.579] | 1.315 [0.519, 2.719] |
| Linux generated | 0.385 [0.144, 1.013] | 0.600 [0.204, 1.234] |

Intervals are paired 95% resamples of complete programs with all repeats together. Each timeout costs at least the 1,600 ms budget. Returning from a solver interruption can take longer. These are compiler measurements, with other local inference active on the same machine. The two environments are Windows and Linux under WSL2. They share hardware.

All 12 high-input and 12 vacuous cases on each host forced the lookup to fall back. The two lookups that missed a false postcondition (Windows 400717, Linux 400711) had already found a valid input for the faulty branch. The verifier then discarded that assignment. The next solver query ran out of time. This suggests an inexpensive way to accelerate a refutation while preserving the proof requirements. See [041](041-design.md).

## Reproduction

The design was frozen at [8cd4158](https://github.com/Bauda/Axiom/commit/8cd41583762c9beb6a09859b1e9decc8dfc62cdc). The implementation and the three controls are in `bench.flow_witness` with Axiom's verification extra. The checks use dev23 with the experimental method selected by the benchmark. The lookup was also applied to the separate service regression search. Its status is recorded with 041.

```sh
python -m bench.flow_witness research/040-windows.csv
python -m bench.flow_witness research/040-linux.csv
python -m bench.flow_witness ../fresh.csv --collect
```
