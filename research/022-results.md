# 022 · State checks matter, text decoding matters more

**15 December 2026 · Single-host measurements** · [Protocol](022-design.md) · [Guarded build](https://github.com/Bauda/Axiom/tree/2ec3da503fff474e6f42cb0d230444188286b7d9) · [Proof-guided build](https://github.com/Bauda/Axiom/tree/cf28e0a8f5256de9adf1a2739e346b0c9c4071fc)

The proof-guided build took **1.228× matched Rust time** for the transition alone, **1.642×** with frame decoding and **1.175×** for complete processes. The geometric mean of process peak memory was **0.774×**. None of the three latency estimates reached 1.10× against this baseline. The worst case was long mixed text. The 512-record frame test took 4.042× [4.021, 4.065] matched Rust. Using the more expensive idiomatic decoder as the only comparator would have hidden much of this gap.

## Paired ratios

Each entry is the geometric mean of Axiom time or memory divided by Rust's with a 95% interval resampling complete rounds. Lower is better. Each build has 40 paired rounds, 44 elapsed workloads and 16 corresponding memory comparisons per baseline. The intervals quantify run-to-run uncertainty on this host. The builds ran in separate sessions, so comparisons across rows for different builds are descriptive.

| Build | Stage | Matched Rust | Idiomatic Rust |
| --- | --- | ---: | ---: |
| Guarded | Transition | 1.292 [1.287, 1.296] | 1.295 [1.292, 1.299] |
| Proof-guided | Transition | 1.228 [1.224, 1.232] | 1.227 [1.222, 1.232] |
| Guarded | Frame | 1.647 [1.641, 1.653] | 0.798 [0.796, 0.801] |
| Proof-guided | Frame | 1.642 [1.638, 1.646] | 0.796 [0.793, 0.798] |
| Guarded | Process | 1.159 [1.154, 1.165] | 0.909 [0.905, 0.913] |
| Proof-guided | Process | 1.175 [1.171, 1.179] | 0.921 [0.918, 0.925] |
| Guarded | Peak RSS | 0.775 [0.774, 0.775] | 0.879 [0.878, 0.879] |
| Proof-guided | Peak RSS | 0.774 [0.774, 0.775] | 0.879 [0.878, 0.879] |

The [guarded appendix](022-base/README.md) and [proof-guided appendix](022-v14/README.md) report every workload and interval, absolute median and p95 times, throughput, memory, build times, binary sizes, hardware diagnostics and raw records. Each session produced 5,280 latency samples. No workload or primary aggregate met the registered replication trigger. No major page faults were reported by the process controller. Linux peak memory was quantized. The largest observed Axiom process reached 1,920 KiB versus 2,304 for matched Rust and 2,048 for idiomatic Rust. The linked allocation probes reported no kernel allocations in this fixed-array suite.

## Where the time went

**Transitions.** In the guarded baseline all four totals and all four key-value cases, plus both wide alert cases, exceeded 1.25× matched Rust. Inspecting the compiler's x86-64 assembly showed 12, 59 and 51 jump instructions including unconditional branches in the respective step functions. Reusing the fresh transition proofs to omit discharged result checks and selected overflow guards reduced those counts to 9, 39 and 42. Every entry still validates the incoming row, including its type ranges and invariant. Rust's implementation relies on exclusive control over the store. A tighter owner boundary may let the compiler exploit the same fact for standalone services.

The average ratio for the key-value transition fell from 1.268 to 1.205 and alerts from 1.244 to 1.165. Three totals cases still exceeded 1.25 in both comparisons. The small wide case was the worst at 1.432 [1.421, 1.445] matched. On the larger local stream, Axiom executed 83 instructions and 11 branches per step against Rust's 67 and nine. This fits an instruction and dependency cost at the checked boundary. Cache misses were 0.02 per record for both. The large wide totals frame also used 2,406 instructions against 974 in matched Rust, pointing to an additional problem in text processing.

**Framed and complete runs.** Each text-only and totals frame workload exceeded 1.25× matched Rust in both builds. At the process level the affected cases were the large wide totals stream, large local UTF-8 stream and both wide UTF-8 streams. All four UTF-8 frame cases and both wide UTF-8 processes also exceeded 1.25× idiomatic Rust. The largest UTF-8 process ratio against matched Rust was 3.397 [3.361, 3.431] on the proof-guided build. The common formatter and process startup dilute decoding costs in short streams.

In the guarded build's large wide UTF-8 test, kernel counters gave 96,194 instructions per record against 24,842 for matched Rust. Cache misses were 0.94 and 0.85 and branch misses 1.38 and 1.97. The Axiom decoder computes candidate byte ranges, remaining lengths and multiple conditional selections even on a plain ASCII byte. The Rust loop takes different paths through the byte classes. Reducing the number of row checks cannot repair this decoder. The next comparison should isolate advancing one complete scalar per iteration and testing a block of common ASCII characters at once.

## Fidelity and reproduction

Both builds separately passed the 2,048-event preflight with 215,787 checked outputs across the preflight paths. Before each timed protocol the runner regenerated and checked all timed inputs, full outputs and final states on in-memory paths. The proof-guided revision also passed 296,064 native differential comparisons across 96 generated two-table programs and three compilation modes. All 96 false output mutations were caught. These are tests of the implementations. No formal compiler correctness claim follows.

The host used a six-core Ryzen 5 2600 running Ubuntu 24.04 on WSL2. Measurements used one logical CPU and no model inference. Normal desktop, repository and lightweight test activity could still contend with the guest. Host scheduling, clocks and temperature were not controlled. The two Rust implementations use the same release settings and the same application state transitions. Rust and Axiom both used LLVM 20.1.8 on generic x86-64. The [protocol](022-design.md) specifies linking, input generation and hardware-counter limitations. For fresh timings use the two linked source revisions.

To audit the published records on the current checkout run

```sh
python -m bench.tables research/022-base --check
python -m bench.tables research/022-v14 --check
python -m bench.streams.report research/022-v14
python -m bench.streams.profile research/022-v14
```

The machine-readable reports also retain paired ratio medians and p95s. These observations cover just the stated service workloads. They leave the full performance target open.
