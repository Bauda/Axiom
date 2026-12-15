# 022 · Which parts of a stateful service cost more than optimized Rust?

**15 December 2026 · Application benchmark protocol.** [Cases](../bench/streams/data.py) · [Rust](../bench/streams/kernels.rs) · [Decoder](../bench/streams/parse.rs) · [Runner](../bench/streams/run.py) · [Analysis](../bench/streams/report.py)

[004](004-scalar.md) measured five scalar kernels. Each service here must also parse a framed message, update exclusively owned state and produce a reply. Predict that the extra guards in the checked transition and per-field decoding will cost more than in the scalar comparison. Treat any per-case elapsed ratio above 1.25 as a priority for diagnosis. A suite-wide speed or memory claim still requires additional workloads.

## Workloads

* **totals** parses two unsigned fields and a nonempty UTF-8 label, hashes bytes and maintains keyed counters with explicit overflow handling.
* **kv** handles reads, conditional writes, retries, expiry and logical clocks.
* **alerts** processes subscriptions, leases, retries, cancellation and acknowledgments across two tables.
* **utf8** exposes strict UTF-8 validation, scalar counting and FNV-1a hashing with a bounded byte slice.

For each service use 4,096 and 65,536 records. Local events concentrate keys in a small set. Wide events spread keys across the tables, include longer or non-ASCII labels, rejected updates and missed selections. Text-only workloads use 512 or 8,192 records with short ASCII labels or longer mixed labels up to 4,000 bytes. Generation uses seed 223741 and preserves event order. Replay the same records from the all-zero store in every arm.

Before timing, check the program with invalid fields, history boundaries, malformed text, overlong lines and EOF fragments. On each timing fixture compare the independent [application models](../bench/applications.py) or a direct Unicode and hash reference with the interpreter. Compare every native output to the expected bytes and check every final state word against the interpreter for both in-memory paths. The two Rust implementations use the same state layout. Abort if any response, state, exit status, timing sample, format or digest fails validation.

## Comparisons

| Stage | Includes | Outside the timer |
| --- | --- | --- |
| step | Typed input, predicates, key checks, table access, transition and reply words | Framing, text metadata, initial reset, final state and reply comparison |
| frame | Each byte slice through decoding, step and reply words | LF scan and text formatting of replies, reset and comparison |
| process | Fork and exec of a fresh application, working set, complete framed input from a cached regular file and output to a temporary regular file, exit and wait | Controller startup, fixture preparation, digest comparison |

There are 44 time comparisons per baseline and 16 process memory comparisons. Text-only has no standalone step timing because the entire useful operation is decoding. Every executable uses the [same C stream driver](../axiom/flow_driver.c). The kernel caller is a separate translation unit with no LTO. The compiler cannot see through the externally linked call. The control builds use Rust 1.90.0, generic x86-64, release optimization, checked overflow, one codegen unit, panic abort, PIC and no LTO. Axiom uses LLVM 20.1.8 on the same target. Both link through the same C compiler and system linker with section collection. See [build settings](../bench/streams/build.py) and [rustc code generation](https://doc.rust-lang.org/rustc/codegen-options/index.html).

Both Rust baselines use safe, fixed-size state and slice indexing. The matched decoder uses a single pass through decimal and UTF-8 data with the same validity conditions as Axiom. The idiomatic decoder uses [standard UTF-8 checking](https://doc.rust-lang.org/std/str/fn.from_utf8.html), string parsing and iterators. Both share ordinary Rust application logic. The wrapping multiply is part of the specified hash. Raw-pointer operations are limited to [borrowing caller-provided bytes](https://doc.rust-lang.org/stable/std/slice/fn.from_raw_parts.html) and initializing output storage. The C caller owns nonoverlapping valid buffers. State starts at zero and is modified only by the chosen program. The Rust services rely on that ownership, while the initial Axiom build checks source invariants and transition guarantees at runtime as well as proving them. No malformed foreign state is injected in timings.

## Analysis plan

Use one logical CPU in Linux on WSL2. Stop inference. Record CPU affinity, compiler and linker versions, build and link times, text, file and stripped sizes. Report Python-initiated builds separately from native execution. Time individual kernels on a monotonic raw clock. Warm each combination before sampling and run an untimed pass in each kernel process. Repeat enough steps to reach one million calls and frame workloads to reach approximately 131,072 calls, capped by eight MiB of repeated slices or one stream if larger. Zero the complete store before each pass. Measure process peak RSS via a small [wait4 controller](../bench/streams/process.c) to reduce inheritance of generator memory. The [peak RSS](https://man7.org/linux/man-pages/man2/getrusage.2.html) is coarsely quantized.

Collect **40 paired rounds** with fresh processes. Shuffle workloads across rounds, then shuffle the three implementations within each workload. Preserve outliers. If a primary stage's overall upper/lower confidence ratio exceeds 1.10 or a workload's exceeds 1.35, run an additional 40 rounds as a separate replication and disclose it. Report both Rust comparisons, retaining every case. Separately record the direct elapsed and memory ratios to the matched baseline. Keep raw absolute median and p95 service times, throughput, memory and paired ratios. Give each workload equal weight within a stage. Resample entire rounds with replacement 5,000 times at seed 223741 and report geometric means and two-sided percentile intervals. These intervals describe timing variability on this host. For regressions, inspect generated assembly and record user-mode event counts in separate instrumented binaries. Unsupported events remain unknown.

Hardware diagnostics use one counter at a time through the [Linux performance event API](https://man7.org/linux/man-pages/man2/perf_event_open.2.html). Collect cycles, instructions, cache references, cache misses, branches and misses in three passes over each larger kernel dataset. Report the median per event only where the counter ran for the entire enabled interval. The event meanings depend on the processor and hypervisor. Linker wrappers count direct calls to five common allocation functions inside the kernel. They cannot establish a full allocator trace of dynamic dependencies. No instrumentation runs inside the primary latency samples.

## Reproduction

Use this revision for the fully guarded implementation. Use the same design and inputs for later compiler revisions, recording each separately. Output directories must be new.

```sh
python3 -m bench.streams.check --events 2048
python3 -m bench.streams.run ../streams --samples 40 --core 4
python3 -m bench.streams.report ../streams
python3 -m bench.streams.profile ../stream-profile --collect --rounds 3 --core 4
python3 -m bench.streams.profile ../stream-profile
```

The initial cross-check at 2,048 events per generated stream covered 215,787 records summed over all paths, boundary streams and implementations with zero differences. The kernel checks also compare the complete final store. This preliminary run measures correctness only.
