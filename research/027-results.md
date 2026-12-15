# 027 · Stateful workloads within the runtime target on one host

**15 December 2026** · [Design](027-design.md) · [Earlier results](022-results.md) · [Source tested](https://github.com/Bauda/Axiom/tree/5ebefd2c17f528435f9a105fb9c99841b2c1185b) · [Original Rust control](027-byte/README.md) · [Revised Rust control](027-scalar/README.md)

After changing UTF-8 decoding and the ownership of persistent state, Axiom took **1.045×** the time of optimized safe Rust for a transition, **1.062×** with frame decoding and **0.939×** for a full process. The geometric mean of peak resident memory was **0.775×**. These figures compare implementations that both advance a complete scalar at a time. The previous Rust byte loop was faster on some workloads. We retained both comparisons.

## Forty paired rounds per session

Each cell gives the geometric mean of Axiom time or memory divided by Rust's, with a paired 95% bootstrap interval. Each workload in a stage has equal weight. The last column gives the highest point estimate across all four comparisons. The two sessions ran separately. Intervals describe variation within a session on this host.

| Stage | Rust byte loop | Rust by scalar | Idiomatic Rust, byte session | Idiomatic Rust, scalar session | Worst |
| --- | ---: | ---: | ---: | ---: | ---: |
| Transition | 1.049 [1.045, 1.053] | 1.045 [1.041, 1.049] | 1.050 [1.046, 1.055] | 1.049 [1.045, 1.053] | 1.175 |
| Frame | 0.948 [0.946, 0.950] | 1.062 [1.059, 1.064] | 0.459 [0.458, 0.460] | 0.459 [0.458, 0.460] | 1.167 |
| Process | 0.905 [0.902, 0.909] | 0.939 [0.936, 0.942] | 0.708 [0.706, 0.711] | 0.710 [0.708, 0.712] | 1.035 |
| Peak RSS | 0.775 [0.774, 0.775] | 0.775 [0.774, 0.775] | 0.879 [0.878, 0.879] | 0.878 [0.878, 0.879] | 0.938 |

The worst case was the small local running totals transition at 1.175 [1.162, 1.190] versus matched Rust in the byte session. No workload exceeded 1.25×. No interval met the replication trigger in the [original protocol](022-design.md). The two appendices above include 10,560 latency samples, raw profiles, all workloads and distributions, absolute times and throughput, build times, linked sizes and process memory. The largest observed Axiom process reached 1,920 KiB versus 2,304 for matched Rust and 2,048 for idiomatic Rust. The RSS readings are coarse. No major page faults were reported.

## What changed

**Text.** The previous 4.042× loss on 512 long mixed records fell to 0.979 [0.973, 0.985] against the byte loop and 1.008 [1.001, 1.015] against the revised decoder. Axiom now tests the complete width before reading a multibyte suffix. It directly handles one-byte input. On the larger mixed input, median instructions per record fell from about 96,194 in the guarded baseline to 22,815, versus 24,842 for Rust's byte loop and 26,587 for its scalar loop. Rust's scalar path was faster on the large wide totals frames, at 231 cycles per record versus 391 with the byte loop and 247 for Axiom. Decoder choice matters even with identical text semantics.

**State.** A standalone service owns its initialized store for the entire execution. Validated transitions preserve its invariant, so the optimized service can dispense with repeated checks on old rows. The [external row ABI](../spec/flows.md) still checks supplied state. Neither path relies on an earlier compilation's proof. In the large local totals transition, Axiom used 76 instructions and nine branches per record versus 83 and 11 previously. Rust took 67 and nine. Cache misses remained near 0.02 per record.

## Decoder selection

On the [calibration checkout](https://github.com/Bauda/Axiom/tree/f4249eec6713e0d219daa85ea4228f19ab14accd) we compared scalar decoding with a second implementation that first tests a block of eight bytes. The fast path accepts only bytes from 0x20 through 0x7f and updates the hash in wire order. Each ratio below uses the unchanged Rust byte loop. These are development results on the four known small cases, 12 paired rounds each. They also appear in the confirmation suite.

| Frame | Old | Scalar | Block then scalar | Idiomatic Rust |
| --- | ---: | ---: | ---: | ---: |
| Totals, local | 1.3857 | 0.7026 | 0.7366 | 1.8134 |
| Totals, wide | 1.7212 | 0.6347 | 0.6452 | 1.4233 |
| Text, local | 3.0652 | 0.9308 | 0.9261 | 2.0614 |
| Text, wide | 4.0376 | 0.9787 | 1.0165 | 1.5032 |
| Geometric mean | 2.3309 | 0.7984 | 0.8179 | 1.6817 |

The block test slightly helped short text but lost on the other three cases. We kept the scalar implementation. The [calibration script](027-calibration/tune.py) combines the two prototypes behind a compile-time flag. We verified all four emitted object files byte-for-byte against the measured prototypes. To repeat, copy that script into the root of the calibration checkout as `tune.py`, use the pinned Linux toolchain and run `python3 tune.py ../calibration`. [Raw calibration samples](027-calibration/samples.csv) contain all five arms.

## Correctness and limits

The release compiler passed the full and boundary [decoder corpora](../bench/utf8.py) before timing. Each of 1,199,873 full and 7,511 boundary records ran with an inaccessible page after the slice at O0 and O3 on both Windows and Linux, yielding 4,829,536 comparisons with zero differences. The GCC address and undefined behavior sanitizers covered the C driver with 300,614 replies at each optimization level. The emitted machine code is outside that instrumentation.

The independent application tests checked 60,076 events on Windows per mode. Linux differential histories checked 296,064 native records across 96 programs and three modes and caught all 96 false mutations. Both Rust controls passed the 2,048-event preflight with the same digest as 022, 215,787 checked outputs per preflight. The timing harness also rechecks generated inputs and final states.

Use the [benchmark commands](../bench/README.md) on the linked dev16 revision. Repeat with and without `--by-scalar` in separate directories. To verify both published appendices from a current checkout run

```sh
python -m bench.tables research/027-byte --check
python -m bench.tables research/027-scalar --check
```

As in 022, the machine was a six-core Ryzen 5 2600 running Ubuntu 24.04 on WSL2. Measurements used a single logical CPU with no competing model inference, generic x86-64, LLVM 20.1.8 and Rust 1.90.0. Host scheduling, clocks and temperature were uncontrolled. The small set of services includes three applications and a text kernel. Suite-wide performance and cross-machine replication remain open.
