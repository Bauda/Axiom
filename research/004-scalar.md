# 004 · Removing redundant arithmetic guards

**2026-12-15 · Linux x86-64 development kernels.** [Protocol and commands](../bench/README.md) · [Guarded samples](004-guards.csv) · [Optimized samples](004-checked.csv) · [Build sizes and times](004-builds.csv)

A guarded implementation was 3.18× as slow as Rust for absolute differences of shuffled numbers. Its assembly chose between two subtractions with an unpredictable branch, then tested for underflow on both paths. The verified program already had a path-specific proof for each subtraction. Rust lowered the equivalent computation to a conditional move.

**Hypothesis.** Reuse the current proof at the exact arithmetic site to enable a conditional move. Preserve external validation. Reject the transformation on a differential mismatch. Separately test a general replacement of two residues added under a third identical modulus with a widened sum and one residue. The latter must prove both safety and agreement on every admitted input before adoption.

## Results

Axiom / Rust elapsed kernel time. Each pair is the matched Rust algorithm followed by an idiomatic Rust version. The latter uses `u32::midpoint`, saturating multiplication and clamping, `abs_diff`, a widened cyclic sum or a checked subtraction and match.

| Kernel and distribution | Guarded / matched | Optimized / matched | Guarded / idiomatic | Optimized / idiomatic |
| --- | ---: | ---: | ---: | ---: |
| Midpoint, edge | 1.017 | 1.003 | 1.014 | 1.001 |
| Midpoint, random | 1.072 | 0.982 | 1.095 | 0.996 |
| Retry, edge | 1.000 | 0.995 | 0.447 | 0.439 |
| Retry, random | 1.006 | 0.990 | 0.370 | 0.367 |
| Distance, edge | 2.318 | 0.996 | 2.329 | 1.009 |
| Distance, random | 3.182 | 0.987 | 3.151 | 0.993 |
| Cyclic, edge | 1.006 | 0.774 | 1.288 | 0.999 |
| Cyclic, random | 1.003 | 0.803 | 1.301 | 1.028 |
| Window, edge | 1.228 | 1.002 | 1.229 | 1.003 |
| Window, random | 1.055 | 0.997 | 1.053 | 1.004 |
| **Geometric mean** | **1.266** | **0.949** | **1.113** | **0.836** |

The optimized kernel geometric mean against matched Rust was **0.949×** (95% paired bootstrap 0.946–0.952). Against idiomatic Rust it was **0.836×** (0.834–0.838), sensitive to the much slower saturating multiplication idiom. Prefer the matched control when interpreting that row. The largest optimized ratio was 1.028×. The modulo rewrite eliminated two constant reductions. The optimized distance function used a conditional move. The repeated subtractions in the window no longer needed overflow branches. The guarded control remains available for diagnosis.

Whole benchmark process time ratios were 0.960× (0.958–0.963) and 0.866× (0.864–0.868) respectively. Peak resident memory ratios were 1.000× for every pair. Linux reported just two high-water values across these small processes, 1,408 and 3,328 KiB. The common caller and input arrays dominate this measurement. It cannot resolve small memory differences. Linked sizes were 16,624 bytes for the Axiom processes and 16,696 for Rust. These are harness sizes.

## Method and limitations

Both use LLVM 20.1.8, generic x86-64, optimization level 3, PIC, one thread and no LTO. Rust 1.90.0 enables overflow checks. A common GCC 13.3 caller and GNU ld 2.42 link the objects. Declaration-level input range checks and preconditions match. No external runtime or discarded errors in the timed loop. Axiom compilation includes verification in an already running process. Rust compile times include rustc startup. Do not compare them as compiler latency benchmarks.

Ubuntu 24.04 under WSL2, six-core Zen+ desktop class. Affinity pinned to one logical CPU. No concurrent model inference. Host scheduler, virtualization, frequency and thermals were not controlled. Two independent builds with the same seeded workloads. Each uses 40 paired rounds, randomized workload and arm order, 1,024 boundary-heavy or 65,536 randomized inputs, 4,194,304 calls per process and a warmup. The harness independently checks all values before launch of the timed loop and checksums afterward. Intervals use 5,000 bootstraps of complete paired rounds, holding workloads fixed. They measure repeatability here, not generalization.

This suite covers five scalar kernels only. It cannot establish Rust parity for memory-intensive workloads, parsing, collections, services or full applications. Reproduce the ratios with `python -m bench.report research/004-checked.csv`. The two guarded ratios above 1.25 in cyclic arithmetic are algorithm differences. Both Rust controls are retained throughout.

## Differential gate

Seed 734005 generated 192 programs. Each program ran on 512 random inputs plus boundary cases and malformed values, across unoptimized guarded, optimized guarded and optimized proof-guided builds. There were 334,137 comparisons against the evaluator, zero mismatches and zero unresolved proofs. These samples cover Linux x86-64. The reference evaluator and lowering share a parser and typed tree. Both could agree on a frontend bug.

## Same-machine repeat

A fresh GitHub clone at [4fd0ed0](https://github.com/Bauda/Axiom/commit/4fd0ed015d1ee47277bfb2fc70ca7e8c3bd552b4) reproduced the optimized run with a new build, the same seed and 40 new rounds. Matched kernel time was 0.948× [0.945, 0.952], whole process time 0.960× [0.957, 0.963] and peak RSS 1.000×. Worst matched ratio was 1.004×. Idiomatic kernel time was 0.835× [0.832, 0.837]. Run `python3 -m bench.report research/004-repeat.csv` on the [repeat samples](004-repeat.csv). This checks checkout and timing repeatability on one host. It does not test portability or an independent task set.
