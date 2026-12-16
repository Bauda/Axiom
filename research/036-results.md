# 036 · Native speed and memory on one revision

**16 December 2026** · [Protocol and commands](036-design.md) · [Measured source](https://github.com/Bauda/Axiom/tree/d1eea9868fb241defff6c021389dc38c1e939666) · [CI on that source](https://github.com/Bauda/Axiom/actions/runs/49725714356)

**Both fresh builds passed the runtime targets on all 56 settings taken together.** Against optimized Rust with matched algorithms the largest of the two geometric means was 0.995× for kernels, 0.970× for complete processes and 0.907× for peak resident memory. The targets were 1.10× for time and 1.15× for memory. All scheduled outputs agreed. The largest elapsed-time disadvantage on one setting was 18.7%. The similar aggregate times conceal slower frame decoding, faster binary pipelines and a sort whose relative timing changed direction between runs.

## What was measured

[Fourteen programs](../bench/README.md) each have two sizes and two distributions. A kernel is a checked scalar call on predecoded input, a service frame including decoding, or a full binary pipeline. Every process starts fresh and includes its input, checks and output writes. The scalar driver accepts multiple rows. Every case gets equal weight. The 12 measurements of service transitions with the decoder removed are diagnostics outside the joint estimate.

A and B are separate clean remote checkouts of `0.1.0.dev31`. There were 40 complete rounds per checkout. A ran scalar, stream and binary in that order. B reversed it. The suite seeds were 360607, 223741 and 241953 respectively. Each checkout supplied 14,880 time observations including the diagnostic transitions and 6,720 corresponding process memory observations. B triggered another 80 rounds of the binary suite, 9,600 more time observations including 4,800 processes. No pooled estimate uses the extension. There were **39,360 timed observations** overall.

The host was an AMD Ryzen 5 2600 running Ubuntu 24.04.3 under WSL2, Linux 6.6.87.2. The launcher and its children used logical CPU 4. No inference, grading or other benchmark ran during measurements. Ordinary host activity and light source editing continued. Neither Linux thermal zones nor hardware monitor temperature inputs were exposed. Host scheduling, clock changes and virtualization remain uncontrolled. This is a repeat on one machine.

Both compilers used LLVM 20.1.8 on generic x86-64. Rust 1.90.0 used an optimized single code generation unit with overflow checks enabled, panic abort and no LTO. The common system toolchain was GCC 13.3.0 and GNU ld 2.42. All release guards were retained. The [build metadata](036-b-stream/builds.json) records the exact flags. The matched baseline uses comparable algorithms, including UTF-8 by scalar and the bounded duplicate-counting sort. The idiomatic baseline uses different Rust library strategies. Its larger gaps in [stream parsing](027-results.md) and [sorting](028-results.md) are sensitive to those choices. Use matched Rust as the primary comparison.

## Joint results

Each entry is the geometric mean of Axiom divided by Rust and its paired 95% resampling interval. Lower is better. Draw 10,000 sets of whole rounds independently within each suite, seed 360613, retaining the workload weights 20, 16 and 20. The intervals measure variation in these runs conditional on the programs and hardware. They do not measure variation across new programs or machines.

| Checkout | Rust control | Kernel | Process | Process peak RSS |
| --- | --- | ---: | ---: | ---: |
| [A](036-a-index.json) | Matched | 0.98781 [0.98233, 0.99329] | 0.96959 [0.96724, 0.97204] | 0.90662 [0.90608, 0.90716] |
| [B](036-b-index.json) | Matched | 0.99490 [0.99012, 0.99961] | 0.96721 [0.96494, 0.96948] | 0.90651 [0.90610, 0.90693] |
| A | Idiomatic | 0.65078 [0.64787, 0.65360] | 0.87365 [0.87095, 0.87625] | 0.93692 [0.93649, 0.93736] |
| B | Idiomatic | 0.65068 [0.64755, 0.65397] | 0.87385 [0.87161, 0.87622] | 0.93718 [0.93676, 0.93760] |

The Linux launcher collects `wait4` high-water marks. The inherited footprint and coarse page accounting can hide small differences. For example, the scalar processes tied in both runs. The memory result concerns standalone programs. The standalone measurements exclude compilation, model inference and evaluator overhead.

## Per-suite evidence

Each link includes every case for both controls, absolute median and p95 timings, throughput, median and largest peak memory, compile and link observations, sizes, hardware diagnostics and raw data. The following ratios use matched Rust.

| Observations | Kernel | Process | Peak RSS |
| --- | ---: | ---: | ---: |
| [A scalar](036-a-scalar/README.md) | 0.952 [0.950, 0.955] | 1.002 [0.997, 1.007] | 1.000 [1.000, 1.000] |
| [B scalar](036-b-scalar/README.md) | 0.952 [0.948, 0.955] | 0.999 [0.996, 1.002] | 1.000 [1.000, 1.000] |
| [A frame](036-a-stream/README.md) | 1.063 [1.060, 1.066] | 0.938 [0.936, 0.941] | 0.775 [0.774, 0.776] |
| [B frame](036-b-stream/README.md) | 1.067 [1.064, 1.069] | 0.939 [0.935, 0.943] | 0.775 [0.774, 0.775] |
| [A binary](036-a-batch/README.md) | 0.966 [0.951, 0.980] | 0.964 [0.959, 0.968] | 0.932 [0.930, 0.933] |
| [B binary](036-b-batch/README.md) | 0.984 [0.972, 0.996] | 0.959 [0.955, 0.964] | 0.932 [0.931, 0.933] |
| [Extra binary](036-more-batch-batch/README.md) | 0.974 [0.963, 0.986] | 0.959 [0.957, 0.962] | 0.931 [0.930, 0.932] |

The [extra binary run](036-more-batch-index.json) yielded 0.666 [0.660, 0.672] for kernels, 0.901 [0.899, 0.903] for processes and 0.924 [0.923, 0.925] for peak RSS against idiomatic Rust. The largest extra matched kernel ratio was 1.117 on `routes` with 524,288 local values.

## Where Axiom loses

**Alert frames.** A's worst kernel took 1.176× [1.158, 1.189] on the local 4,096-event alerts feed. B took 1.180× [1.173, 1.188]. The isolated transition ratios there were 0.928 and 0.929. Across all service transitions the ratios were 1.046 and 1.048. On the larger local alerts feed the [second profile](036-b-stream/README.md#hardware-diagnostics) reports 256.35 versus 225.55 cycles and 991.75 versus 823.27 instructions per frame. Axiom executed fewer branches, 185.46 versus 229.48, with 1.60 versus 1.45 misses. Both profiles recorded a median of zero direct allocation calls in the measured region. Linked wrappers can miss allocations inside dynamic libraries. Axiom retains a separate [decimal helper](036-b-stream/symbols.json). The [Rust parser](../bench/streams/parse.rs) requests inlining. Testing the call boundary and repeated per-field checks is a useful next experiment. These observations alone cannot attribute the gap to one instruction or transformation.

**Sorting.** B's worst kernel was the local sort with 16,384 values, 1.187× [1.117, 1.287]. A measured 1.029× [0.903, 1.158] and the extension 1.091× [1.013, 1.171]. The larger local sort was the only individual workload with an interval width ratio above 1.35 in both checkouts. For 524,288 values the matched ratios were 0.847 [0.712, 1.008] and 1.155 [0.990, 1.359]. The median Axiom times were 1.174 and 1.191 ms. The Rust medians moved from 1.879 to 1.084 ms. The 80-round extension measured 0.981 [0.859, 1.125], with an interval width ratio below the trigger for both controls. The process ratio in that extension was 1.002 [0.986, 1.019]. There is no reliable kernel winner for this case. See also the [earlier timing-window test](028-window.md).

**Complete processes and memory.** The largest matched process ratio in each checkout was the large wide key-value feed, 1.040× and 1.032×. The largest matched memory ratio was 1.000× in both. Against idiomatic Rust the largest kernel ratios were 1.059× and 1.048× on wide readings. The largest process ratios were 1.018× on wide peak in A and 1.025× on wide transcode in B. The largest memory ratio was 1.217× on the wide 524,288-value sort in all three measurements. In B that was 9,344 versus 7,680 KiB, with matched Rust at 9,728 KiB. No setting exceeded 1.25× as a point estimate. Several individual intervals include larger slowdowns.

## Verification and reproduction

Before timing, the scalar checker validated 90 rejection cases and 120 dataset runs, repeated with the C harness instrumented. The stream check exercised 2,048 events and the binary check exercised 150 invalid records and 120 dataset runs. The [audit](../bench/release.py) checks schedule, identities, toolchain, input fingerprints and evidence hashes. The seven tables regenerated without changes. The public [paired summary](036-comparison.json) and [extension](036-extension.json) recomputed byte for byte against the private calculations.

```sh
python -m bench.release check research/036-a --repeat research/036-b
python -m bench.release check research/036-more-batch
for d in research/036-{a,b}-{scalar,stream,batch} research/036-more-batch-batch
do
    python -m bench.tables "$d" --check
done
```

The loop uses Bash brace expansion. To repeat the measurement, use the [frozen protocol](036-design.md) and a fresh output directory for each run. Keep both original runs when an extension is required.
