# 024 · Binary processing and temporary collections

**15 December 2026 · Native development protocol.** [Cases and independent answers](../bench/batches/data.py) · [Axiom sources](../examples/batches/README.md) · [Rust implementations](../bench/batches/kernels.rs) · [Runner](../bench/batches/run.py)

Can the compiler fuse local operations into fast slices without spending more on temporary collections? Expect binary conversion and reduction to be close to optimized Rust. Stable grouping materializes two intermediate spans, which may cost more than an idiomatic Rust implementation. Inspect every observed ratio above 1.25, including cases obscured by an aggregate. Publish negative results.

## Workloads

Every program processes 16,384 and 524,288 integers under two distributions. Inputs are generated at seed 241953. Wide inputs are uniform over all words in the format. Local inputs for transcode, peak and order use a dictionary of 32 values including zero and the maximum. Local readings include a rejection each 32 records and otherwise round values at or below 50,000. Local routes spread packets across 32 of 4,096 queues with randomized upper bits.

| Program | Calculation | Output |
| --- | --- | --- |
| transcode | Decode u32 big endian and re-encode little endian | One word per input |
| peak | Maximum of a little-endian u32 slice with zero identity | One word |
| readings | Select valid big-endian u16 measurements, round tenths to units | A little-endian u16 subsequence of converted values |
| order | Ascending unsigned sort of little-endian u32 values | Sorted words including duplicates |
| routes | Stable grouping by the low 12 bits of each little-endian u32 | Original words by ascending queue, in arrival order within each queue |

Before measurement run boundary tests including empty input, partial final records and excess length. Check every fixture against a separate Python oracle, the materializing interpreter, two safe Rust implementations and the fresh proof-based Axiom build. The initial gate compared 150 boundary invocations and 120 complete native datasets without differences. Fixture fingerprint `40f210d828687978314d5cff8cb04312093c68f1845f8fce98d4922f33f66b00`. Validate return codes and output digests on all timed runs.

## Comparison

Use the [022 toolchain and platform](022-design.md), generic x86-64 on one WSL2 logical CPU, Rust 1.90.0, LLVM 20.1.8, checked arithmetic, no LTO and a common system linker. The same driver supplies input, output and arena capacity. Use Rust [byte conversions](https://doc.rust-lang.org/std/primitive.u32.html) on byte arrays with alignment one. The ABI borrows disjoint slices and handles unwritten storage through [MaybeUninit](https://doc.rust-lang.org/std/mem/union.MaybeUninit.html). A conversion to a [mutable word slice](https://doc.rust-lang.org/stable/std/slice/fn.from_raw_parts_mut.html) occurs only after initializing every element. No guest can supply a pointer. Rust bounds checks and Axiom bounds and protocol checks remain enabled.

Both Rust baselines use the same direct idioms for transcode, peak and readings. For order, matched Rust uses four checked byte-radix passes like Axiom. It initializes its temporary word slice before borrowing it. Idiomatic Rust uses [sort_unstable](https://doc.rust-lang.org/std/primitive.slice.html#method.sort_unstable) on the first span. Reordering equal integers is unobservable. For routes, matched Rust uses word and key spans and checked growable vectors while idiomatic Rust routes decoded values directly and consumes the queues without separate materialization. Axiom uses its compiled key expression and growable C vectors. Compare these separately. The process driver reserves the same arena size for all arms. The idiomatic Rust programs may leave pages untouched.

## Measurement

For each of 20 workloads measure a hot kernel and a full process. The [caller](../bench/batches/caller.c) warms once, calls a separately linked function in a loop and checks results outside the measured span. It reuses input and output buffers. Each invocation initializes its own logical state. Time at least 4,194,304 input items or 262,144 for order and routes. Round up to complete invocations. Dynamic allocation and release inside a call are timed. Full processes use the [022 controller](../bench/streams/process.c) with fork, exec, cached input, output to a temporary regular file, exit, wait and peak RSS. Record build duration and executable sizes separately. Do not mix instrumentation or model inference into latency runs.

Collect 40 paired rounds, shuffling workloads and implementation order within each round after warming all combinations. Analyze kernel latency, process elapsed time and peak resident memory separately. Give each workload equal weight. Resample complete rounds 5,000 times at seed 241953. Report raw samples, absolute median and p95 times, throughput, paired geometric means and percentile 95% intervals. Replicate for 40 additional rounds if the width ratio of upper to lower endpoints exceeds 1.10 for an aggregate or 1.35 for an individual workload. Preserve both runs. Inspect assembly and collect the [022 hardware counters](022-design.md) separately, with three rounds per larger kernel. Report direct allocation calls per invocation with their coverage limits.

```sh
python3 -m bench.batches.run check --core 4
python3 -m bench.batches.run run ../batch-time --core 4 --samples 40
python3 -m bench.batches.run report ../batch-time
python3 -m bench.batches.run profile ../batch-profile --core 4
python3 -m bench.batches.run counters ../batch-profile
```

These cases complement the stateful and scalar suites. They cover no arbitrary external services or thread scheduling. A system-wide verdict requires accounting for the other suites and all adverse workloads.
