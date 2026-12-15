# 024 · Binary pipelines came close overall, with two large gaps

**15 December 2026 · Single-host measurements** · [Protocol](024-design.md) · [Frozen source](https://github.com/Bauda/Axiom/tree/f013b5d4e750fbe3d2c432cd822abfbc8f7cffef) · [All workloads and counters](024-initial/README.md)

Axiom took **1.068×** the kernel time of Rust using matched algorithms and **1.120×** the time of idiomatic Rust. The latter missed the 1.10× target. End-to-end process time and process peak resident memory fell within the respective aggregate targets for this suite. Sorting repeated values and grouping large streams need attention.

| Stage | Matched Rust | Idiomatic Rust |
| --- | ---: | ---: |
| Kernel | 1.068 [1.059, 1.077] | 1.120 [1.108, 1.131] |
| Process | 0.975 [0.969, 0.982] | 1.017 [1.011, 1.022] |
| Peak RSS | 0.923 [0.922, 0.924] | 0.991 [0.990, 0.992] |

Ratios divide Axiom by Rust. Smaller is better. Each is a geometric mean over 20 workloads, with a paired 95% bootstrap interval over 40 complete rounds. All 4,800 timing samples passed the byte checks. None of the registered width thresholds triggered a second run. Between-host variation and behavior on larger workloads are unknown.

## Cases over 1.25

**Sort.** With a small dictionary and repeated values, the two integer sorts took 2.856× [2.612, 3.119] and 2.708× [2.481, 2.964] idiomatic Rust in the kernel. The larger one took 1.558× [1.506, 1.615] as a process. Axiom's four radix passes incur nearly the same work regardless of duplicates. The idiomatic Rust sort used 53.1 instructions per item on the larger local distribution versus 171.6 on wide words. Axiom used 111.8 on each.

The large local and both wide kernels also exceeded 1.25 against the matched radix implementation, with the largest ratio on the small wide input at 1.539 [1.399, 1.695]. Matched Rust took 80.5 instructions per large input item. Disassembly of the C helper shows variable-count shifts in its counting and distribution loops. Test independent histograms and fixed shifts before specializing for repeated values. Keep all bounds checks. On wide values the current implementation already took about 0.79× to 0.80× idiomatic Rust kernel time.

**Stable groups.** Against idiomatic Rust, the large wide kernel took 1.303× [1.252, 1.358], the large local process 1.290× [1.270, 1.309]. Large input memory ratios reached 1.367× for local and 1.397× for wide traffic. The largest resident set was 13,056 KiB compared with 9,344 for idiomatic and 13,440 for matched Rust. Every implementation made 433 direct allocation calls on the large local workload and 26,480 on the large wide one per invocation. Axiom's helper allocates a directory, grows buckets and copies their contents back. The two materialized spans in Axiom and matched Rust add traffic. The large wide kernel had 1.175 cache misses per record versus 0.822 for the direct Rust version. Test computing offsets and scattering in arrival order, preserving stability. Keep the allocation-heavy workload as an independent comparison even after optimizing the common case.

## Checks and boundaries

The release configuration used the [same host and timing policy as 022](022-results.md) with no simultaneous model inference. The judge checked packets and lengths before timing. The preflight covered 150 boundary invocations and 120 complete native datasets. Each measured process wrote to a fresh temporary output and reported no major faults. Only user-mode counters with full running time were used. Allocator wrappers observe linked calls to the specified functions. Memory readings are coarse. The [appendix](024-initial/README.md) includes one-time build measurements, individual medians, p95s, rates and raw files.

```sh
python -m bench.tables research/024-initial --check
python -m bench.batches.run report research/024-initial
python -m bench.batches.run counters research/024-initial
```

For fresh timings use the [frozen revision](https://github.com/Bauda/Axiom/tree/f013b5d4e750fbe3d2c432cd822abfbc8f7cffef) and [full commands](024-design.md).
