# Evidence ledger

## 2026-12-15 · Public development cases

[First contact](001-first-contact.md) found zero accepted answers in either one-shot local arm. This is a failure of the initial interface on 12 development tasks. These results have no frontier control.

Run `python -m unittest discover -s tests -p test_exhaustive.py -v`. Of 32,896 ordered u8 pairs with the lower endpoint first, direct addition overflows on 16,384. Halving first loses a unit on 8,256. Adding half the gap to the lower endpoint has zero failures. This is exhaustive interpreter evidence for one small domain. It says nothing about model quality.

| Target | Current evidence |
| --- | --- |
| Local vs frontier success and cost | Unmeasured |
| Same model vs conventional tools, ablations | Unmeasured |
| Time, energy, tokens and labor per change | Unmeasured |
| Native runtime and memory vs optimized Rust | Unmeasured |
| Safety | Both examples proved over their full domains, with witness replay on bad edits. Run `axc verify examples/midpoint.ax` and `axc verify examples/retry.ax`. |
| Cold agent discovery, repair and commit | Unmeasured |
| Warm incremental p95 on 10,000 definitions | Unmeasured |
| Replicated advantage | Unmeasured |

## Next tests

1. Check safety, non-vacuity and functional correctness over complete machine domains. Replay counterexamples.
2. Execute native artifacts and compare with independent oracles.
3. Investigate contract-directed synthesis and ambiguity. Compare fresh local agents on public tasks before locking any study.
