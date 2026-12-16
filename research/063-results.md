# 063 · The proof worked on every challenge, with a slow tail on Windows

**16 December 2026 · Development result** · [Design and reproduction](063-design.md) · [Frozen source](https://github.com/Bauda/Axiom/tree/6b4b409ca378ac139c23a6be3d5c3de3cdf2b3c8) · [Windows](063-compare-win.csv) · [Linux](063-compare-linux.csv) · [Native checks](063-native.csv)

**Keep the combined method experimental.** It proved 24 of 24 intended rewrites, up from 12, and replayed all 24 deliberate faults on both systems. It lost no proof. Windows p95 exceeded the two-second adoption limit by 604 ms. The two operating systems shared a Ryzen 5 2600 host. A separate local GPU study was active during these compiler measurements. Native checks here measure correctness only.

| Method | Proved / 24 | Refuted / 24 | Total queries | Windows median / p95, ms | Linux median / p95, ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| State | 12 | 24 | 533 | 47 / 1,146 | 38 / 746 |
| Projection | 22 | 24 | 503 | 45 / 674 | 38 / 498 |
| Future | 20 | 24 | 604 | 87 / 3,505 | 62 / 2,573 |
| Together | **24** | **24** | 572 | 72 / 2,604 | 54 / 1,834 |

Each timing includes safety checks on both sides. A full table contains 192 comparisons. All fields other than elapsed time matched across hosts, including the witness bytes, proof keys and number of solver queries. This is a fixed engineering challenge. The proportions do not estimate the success rate on unrelated code.

## Which relations helped?

Projecting a remembered word through its later maps settled ten additional rewrites with the help of clipped quota comparisons. Checking future inputs without those projections settled eight additional rewrites. Six of these gains overlap. Projection left two correct rewrites open, `hidden_zero` and `masked_scan`. A filter between a stored value and its decoding map means the projection stops too early. The observation under a continuation also captures **whether an output appears**. That gives information even when a value is suppressed.

A diagnostic rerun of `nested_scan` spent 3.31 of 3.86 seconds in the last solver query on Windows. The formula moves between integer comparisons and bitwise operands. Repeating `skip_identity` also showed a large timing change. A single slow query warrants investigation of the encoding and replication under a quieter load.

## Correctness and remaining gaps

The [small-domain comparison](063-small.csv) left 11 genuine equivalences unresolved. On the fixed challenge, Future alone timed out on the correct `nested_scan` rewrite. All other inconclusive answers reflected incomplete induction. No unresolved result was treated as a difference. All refutations replayed through the original interpreter.

Each host independently built 144 native programs, guarded and optimized, representing 72 distinct challenge roles. They agreed with the interpreter on 678 executions per host including every reported counterexample. Both produced the same output table hash `0fffb34022e5f22eae95a0c51481b7c1786ebbbef1bfd4e04e208a388bb2f2c8`. The table identifies executed corpora and answers through digests. It makes no claim about binary reproducibility across operating systems.

Use `python -m bench.sequence_study report research/063-compare-win.csv` and repeat with `063-compare-linux.csv`. The reported gate is preliminary per host. Adoption also depends on the other host and differential checks. The installed command surface and code generator are unchanged.
