# 028 · Sorting repeated values and grouping by stable positions

**16 December 2026 · Single-host measurements** · [Design](028-design.md) · [Tested revision](https://github.com/Bauda/Axiom/tree/1d554c30328b6ae8e37c145f2dfb0802f2525b3d) · [First 40 rounds](028-opt/README.md) · [Second 40 rounds](028-replica/README.md)

After the changes Axiom used **0.985× matched Rust kernel time** in both sessions, **0.960× and 0.961×** for complete processes and **0.931×** for process peak memory. Both Rust controls met the aggregate comparison targets for this set of binary tasks. The duplicate-heavy sort still had a wide interval.

## Ratios to optimized Rust

Each entry is the geometric mean of Axiom time or memory divided by Rust's across 20 workloads, with a paired 95% interval resampling rounds. The two sets of 4,800 valid samples are kept separate. The [older builds](024-results.md) used the same inputs and a different matched algorithm. The idiomatic Rust control retained its original algorithms.

| Stage | Matched, first | Matched, repeat | Idiomatic, first | Idiomatic, repeat |
| --- | ---: | ---: | ---: | ---: |
| Kernel | 0.985 [0.969, 1.000] | 0.985 [0.972, 0.998] | 0.670 [0.662, 0.678] | 0.671 [0.664, 0.678] |
| Process | 0.960 [0.956, 0.964] | 0.961 [0.957, 0.966] | 0.903 [0.899, 0.906] | 0.903 [0.899, 0.907] |
| Peak RSS | 0.931 [0.930, 0.933] | 0.931 [0.930, 0.932] | 0.924 [0.923, 0.926] | 0.924 [0.923, 0.926] |

The worst elapsed ratio in the first session was 1.213 [1.015, 1.448] for 524,288 words with repetitions against the matched kernel. The interval width ratio exceeded 1.35 against both comparators, triggering the registered repeat. The same case took 1.007 [0.843, 1.209] matched Rust in that session. Its matched interval remained wide. The largest elapsed point estimate in the second session was 1.138 [1.032, 1.260] for grouping 524,288 local values versus the matched kernel. No elapsed ratio exceeded 1.25 in either run. The [timing window diagnostic](028-window.md) investigates the residual uncertainty separately.

## Explaining the change

**Sort.** On repeated values the compiler runtime tries to count a bounded number of exact u32 words before resorting to four stable radix passes. The matched Rust program uses the same slot hash, probe bound and entry limit. The C helper uses insertion sort for the small set of representatives. Rust uses its unstable key sort. The idiomatic control sorts the entire slice directly. For 524,288 records in the repeated distribution, kernel time versus the latter fell from 2.708× in 024 to 0.409× and 0.375×. The smaller repeated distribution fell from 2.856× to 0.430× and 0.428×. On the large wide distribution the ratios improved from 0.789× to 0.611× and 0.593×.

The large repeated case used 22.26 instructions per record in Axiom versus 20.88 in matched Rust, 53.11 in idiomatic Rust and 111.8 for Axiom in 024. The new fallback uses four explicit byte positions in the histograms and scatters. It took 73.77 instructions per large wide record with bounds checks. Large wide sort RSS remains 1.217× idiomatic Rust because the radix path touches a second span. The repeated distribution uses 0.950×.

**Group.** At a final permutation, Axiom counts keys, assigns stable positions and scatters directly into the wire format. On large wide input, kernel time relative to the version using a vector per group fell from 1.303× to 0.450× and 0.483×. The peak memory ratio fell from 1.397× to 0.795× in both sessions. Large local input moved from 1.367× to 0.967× RSS. The new helper and matched Rust needed one direct allocation per invocation versus 26,480 on the wide and 433 on the local input with idiomatic vectors. Cache misses for the wide Axiom kernel were 0.25 and 0.35 per record, down from 1.175. The largest resident sets in both runs were 9,344 KiB for Axiom, 9,728 for matched Rust and 9,344 for idiomatic Rust. The RSS readings are coarse. No major page faults were reported.

No other large case in either affected family regressed by more than 10% relative to the unchanged idiomatic control, including elapsed and memory comparisons. This is a comparison across sessions on a development suite. The intervals above measure timing variation on this machine only.

## Fidelity and reproduction

Both builds used the [024 protocol](024-design.md) on the same six-core Ryzen 5 2600 running Ubuntu 24.04 under WSL2. Measurements used one logical CPU and no concurrent inference. Scheduling outside the guest, clock speed and temperatures were uncontrolled. The harness checks every timed reply. Both runs passed the original boundary and full-input checks. The separate preflight matched the 024 fingerprint for 150 boundary invocations and 120 complete native datasets.

The [edge tests](../bench/batch_edges.py) matched all 96 independently generated datasets in three Axiom builds on each platform and another 64 executions of the Rust controls on Linux. They include wraparound collisions, a 129th distinct word at the end of the sequence, ascending and descending order, multiple permutations, 1 and 65,536 keys, both byte orders and narrowing. The [ABI tests](../tests/test_batch_native.py) force allocation failures, a bad destination and late dictionary fallback. The generated differential suite matched 510 Windows batches with 614,925 input words and 2,040 Linux batches with 2,459,700. All 125 false mutations were caught. Linux address and undefined behavior sanitizers covered the C driver and helpers. Generated machine code was tested separately.

Run the [benchmark commands](../bench/README.md) at the linked revision for fresh timings. Use distinct directories per session. The appendices include absolute median and p95 times, throughput, compiler and linker costs, binary sizes, profiles, memory, input and binary hashes and raw samples. Audit the results with

```sh
python -m bench.tables research/028-opt --check
python -m bench.tables research/028-replica --check
```

These figures cover five binary programs. A combined release comparison across scalar, service and collection workloads still requires a common frozen revision.

## Assembly and timing follow-up

Inspection with `objdump -M intel -d` of the pinned order kernel shows only constant shift amounts in `ax_radix`. Its single call goes to the stack-check handler. The route kernel's `ax_ranks` calls `calloc` once and releases that buffer with `free` on success or error. The [longer clock windows](028-window.md) left the repeated-value timing unresolved.
