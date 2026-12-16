# Native development gates

Use the full installation in the root README on Linux x86-64, a C toolchain with GNU binutils and [rustc](https://doc.rust-lang.org/rustc/codegen-options/index.html) 1.90.0. Z3 and LLVM are the pinned Python wheels. Stop inference and run on an otherwise idle machine. Use one available logical CPU, replacing 4 if necessary. Output directories must be new.

```sh
python3 -m bench.differential --programs 192 --seed 734005 --inputs 512
python3 -m bench.run ../guarded --policy guarded --samples 40 --core 4
python3 -m bench.run ../optimized --policy simplify --samples 40 --core 4
python3 -m bench.report ../optimized/samples.csv
```

The runner validates each result before timing and uses the same opaque C caller in separate processes. Each emits kernel time, process peak resident memory and checksum. The parent records process time including startup. Reports give Axiom divided by Rust. Each tuple contains geometric mean, paired bootstrap 95% lower and upper bounds, median and p95. See the [experiment](../research/004-scalar.md) for design and limitations.

The generated-program gate compares independent interpreter results with unoptimized guarded, optimized guarded and proof-guided objects linked into a separate test binary. It includes valid inputs, range errors, false preconditions, short-circuiting, casts, signed values, division and nonlinear operations. It records solver unknowns and attempts to shrink an observed discrepancy. It is not a general compiler proof.

## Incremental scalar fixture

Use a separate idle run with the pinned verify extra. `python -m bench.incremental ../leaf --core 4` pins the benchmark process to one logical CPU and builds 10,000 distinct verified definitions in one transaction on a local temporary volume. The first edit after the import and 12 warmups are recorded separately. Each of the next 200 edits uses a fresh session in the same process, a distinct granted leaf and a fixed seed. The body changes from a minimum to a conditional at a new threshold. The postcondition still requires the output to be no larger than the input.

The check interval includes opening the snapshot, loading the authorized definition, parsing the new body and checking the draft. Verification is separate. Publication performs another fresh proof and a durable SQLite commit. No model or cache supplies proofs. The runner reopens the store, audits reachability and compares every definition and hash with an independent reconstruction. A timeout is a recorded failure. The reported p95 uses nearest rank. Use `python -m bench.incremental ../leaf --report` to recompute. This scalar fixture has no callers and cannot measure invalidation fan-out.

## Shared dependency

Use `python -m bench.fanout ../fanout --core 4` on an idle host. A change to a common rule in a 10,000-definition module affects every linked identity. The control re-resolves all sources with a warm proof set. Initial verification and a full independent save are measured separately. See the [design](../research/010-fanout-design.md) and [results](../research/010-fanout.md).

## Frame correctness

`python -m bench.utf8` checks the native decoder at both optimization levels against an independent strict decoder on every byte and pair of bytes, malformed fragments and random strings. Add `--full` for every Unicode scalar encoding. On Linux, run `python3 -m bench.flow_sanitize` for GCC address and undefined behavior instrumentation of the frame driver linked to both generated objects. This instruments the C boundary only.

## Stateful histories

`python -m bench.verify_apps` sends the same history to the independent Python application model, Axiom's reference machine and both native optimization levels. The default adds 20,000 random records per application to a fixed boundary history. Check all outputs, then prove and reject each deliberate modification using external behavior. Use `--random 100` for the short gate.

For decision changes run `python -m bench.policy_lab --full --plain` then `python -m bench.policy_lab --full --ablate`. The latter requires matching ordered suggestions between the symbolic screen and ordinary full checks. Both compare each candidate with a separate target after proposals. See the [calibration results](../research/019-policy.md).

## Stateful services

[022](../research/022-design.md) compares all three applications and a separate UTF-8 and hash program against two Rust decoders. Use the Linux toolchain above. Run `python3 -m bench.streams.check --events 2048` for correctness. The isolated timing command is `python3 -m bench.streams.run ../streams --samples 40 --core 4`. Use `python3 -m bench.streams.report ../streams` to recalculate the estimates. Collect the optional hardware counters in a separate process as described in the protocol. Avoid concurrent inference during timing and counter collection. The [full results](../research/022-results.md) include all raw records. Run `python -m bench.tables research/022-v14 --check` to verify the generated appendix.

The [027 follow-up](../research/027-design.md) uses the executable's private tables. Use `--by-scalar` on the stream check, run and profile collection commands to test the second matched Rust decoder. Without that flag the matched Rust decoder uses the earlier byte loop. Run `python -m bench.utf8 --full` and `python -m bench.utf8 --edge` separately. The C probe places each input immediately before an inaccessible page. [Results and calibration](../research/027-results.md) include all three Rust implementations.

On Linux the scalar differential test renames symbols with `objcopy` and uses `cc` to link a group at a time. On Windows it uses the standard Axiom MSVC linker for a separate executable per definition and mode. Both callers transmit signed 64-bit inputs, including out-of-range values where representable, and compare the ABI status and result with the interpreter. The Windows path needs no binutils.

## Stateful differential testing

Use `python3 -m bench.transition_fuzz --programs 96 --events 1024` with the verify and native extras. The generator varies field widths, capacities, two independent key domains, command ordering and simultaneous writes. It checks an independent mathematical model, rejects an incorrect output mutation and compares every reply from three executable modes. On a mismatch a deterministic reducer removes chunks from the failing history. The seed and program index recover the application. Unknown proof outcomes stop the run.

## Bounded binary sequences

Run `python -m bench.batch_fuzz --programs 25 --records 4096` for generated pipelines, oracle checks, three native modes, malformed input, mutation and failure reduction. On Linux use `python3 -m bench.batch_fuzz --programs 100 --records 4096 --sanitize` to instrument the C driver and collection library. The LLVM output is separate. Run `python -m bench.batch_proofs ../proofs.csv --collect`, then repeat without `--collect` for the [paired proof controls](../research/023-design.md).

[024](../research/024-design.md) adds two Rust arms and full binary application measurements. Use `python3 -m bench.batches.run check --core 4` on a Linux host with the pinned Rust compiler and LLVM. Run the separate timing and profile commands in the protocol when the host is free of inference. [Results](../research/024-results.md) include all raw samples and profiles. The batch and stream studies share the paired schedule, process measurement, release linking, hardware probes and report code.

For [028](../research/028-design.md), run `python -m bench.batch_edges` on either host. For both Rust controls and an instrumented C runtime run `python3 -m bench.batch_edges --rust --sanitize` on Linux. These cases include deliberate hash collisions, late fallback, both byte orders and stable groups up to 65,536 keys. The C sanitizers cover the helpers and driver. Run [the buffer tests](../tests/test_batch_native.py) for forced allocation failures, incorrect ranks and sentinel checks.

## Composing modules

[032](../research/032-results.md) and [033](../research/033-results.md) provide the commands for hand-authored contracts. For weak targets and one to four examples, replay the [034 study](../research/034-results.md) with `python -m bench.wiring_score research/034-menus.json research/034-native.csv`. The reported coverage measures what is present in menus before model selection.

For [043](../research/043-results.md), run `python -m bench.retire replay research/043-linux.json` to recreate and compare forty saved migrations. For the full experiment use both search records and the native output table. The report rejects a missing migration, unexpected edit shape, unrecognized source or changed output digest.

## Common release benchmark

[036](../research/036-design.md) specifies 56 settings, 40 paired rounds and two clean checkouts of a single commit. First run `python3 -m bench.scalars.run check --core 4 --sanitize` on Linux. For a timing run with inference stopped, use `python3 -m bench.release run ../036-a --core 4`. Choose an available core and a fresh destination outside the checkout. The command produces per-workload tables, instrumented diagnostics and an index for auditing. Run `python -m bench.release check ../036-a` to validate the evidence and recompute the combined estimates. Add `--repeat ../036-b` to check the reverse-order run against the same source revision, core, programs and toolchain and to see which suites need an extension. The process measurement uses the actual production drivers including argument parsing and output. The kernel timer excludes process startup.
