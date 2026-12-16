# 036 · Native comparison on a common compiler revision

**16 December 2026 · Planned development benchmark.** [Scalar precedent](004-scalar.md) · [Services](027-results.md) · [Binary pipelines](028-results.md)

The best measurements so far came from different versions. The first scalar process timing included checks and warm-up. It cannot tell us how fast the actual command-line program completes a batch. We will rerun the workloads at one revision with a common timer, full input checks and a separate end-to-end process measurement.

## Fixed set and decision

Five checked scalar functions, the three maintained stateful examples plus UTF-8 processing, and five binary programs. Cross two distributions with two input sizes per program. Use all **56** settings. Every setting has the same weight. Report these distinct measurements against both safe Rust controls.

- **Kernel** uses predecoded scalar inputs with one ABI call per row, complete stateful frames including decoding, or a full binary pipeline. Exclude host setup and process startup. Also report the twelve stateful transition settings without decoding.
- **Process** uses the production CLI driver and includes startup, input decoding, kernel, formatting and final writes. Use the same `--batch` driver for the three scalar implementations. Its output includes rejected preconditions. For the other applications use the same stream grant and compatible native process harness from the prior studies.
- **Memory** is the high-water mark in KiB of a fresh process for the identical input. Measure with the small Linux launcher and `wait4`. Its own inherited footprint and the host's RSS quantization limit precision. Publish peak and median observations.

Predict geometric means within 1.10 times optimized Rust for both times and within 1.15 for peak memory in both clean runs. Treat the matched Rust implementation as primary. Report all idiomatic comparisons alongside it. Show the largest individual ratios and investigate every point estimate above 1.25, including cases where coarse memory or a wide interval limits inference. Keep every failure visible. No aggregate substitutes for missing cases or covers unrelated programs.

## Execution

Run two fresh clean checkouts of the same Git commit on the same host. Verify toolchain and fixtures before timing. Use the existing generic x86-64 LLVM 20.1.8 backend, Rust 1.90.0, single codegen unit, overflow checks on, panic abort, no LTO and common system C flags and linking. Use the matched by-scalar UTF-8 decoder from 027. Preserve the idiomatic alternative throughout. No concurrent inference, live grading or other benchmark. Pin the launcher and children to one available logical CPU. Record OS and CPU class plus available thermal readings in the report. State any unavailable indicators and virtualized scheduling limits.

Use 40 complete paired rounds per suite in each checkout. The first checkout runs scalar, stream, then binary. Reverse that order in the second checkout. Randomize program settings and arm order within each round using the published seed for each suite. For scalars use seed 360607, distributions from 004 with both 1,024 and 65,536 inputs and 4,194,304 calls per timed kernel. Run one fresh process without warm-up calls for each process sample. Every timed program must return the expected full byte stream. Execute the separate instrumented profiles after latency measurement. Check every profile's output too.

For each suite report geometric means of paired Axiom/Rust ratios with the existing paired 95% resampling intervals and absolute medians and p95. For the joint result use means of log ratios over settings and rounds. Make 10,000 independent draws of whole paired rounds within each suite, seed 360613. Preserve the 20/16/20 weights. Report 2.5% and 97.5% quantiles and the worst individual point. Intervals describe run variation on this host conditional on these programs. They do not sample new programs or machines. Flag individual intervals with upper/lower above 1.35 or stage aggregates above 1.10. The full second run extends the first. Repeat each suite flagged in the second run for 80 rounds and publish the extension separately.

## Correctness

Use the original independent generators and expected functions. Cross-check all scalar inputs in the interpreter including rejections. Compare the three linked implementations for six invalid scalar records per program and both process and kernel on all valid files. Every program retains the release guards and effects. Validate the public tables against the schedule, sample count, recorded targets, toolchain, input fingerprints and build inventory. Profile allocation calls and available hardware events independently. Any wrong answer blocks a runtime claim and becomes a regression case.

## Commands and admission

From the repository root in an isolated Linux environment, check the normal and instrumented runners. The sanitizers instrument the C caller and CLI driver. The linked Axiom and Rust object files are ordinary release objects.

```sh
python3 -m bench.scalars.run check --core 4
python3 -m bench.scalars.run check --core 4 --sanitize
python3 -m bench.streams.check --events 2048 --by-scalar
python3 -m bench.batches.run check --core 4
python3 -m unittest discover -s tests -p test_release.py
```

Record the same commit at both checkouts. Use a fresh, writable prefix **outside** either checkout for each measurement. The invocations below run sequentially. The templates assume one common parent directory.

```sh
# First checkout
python3 -m bench.release run ../036-a --core 4
# Second checkout
python3 -m bench.release run ../036-b --core 4 --reverse
# Only for a suite with a second width trigger, here illustrated for the binary suite
python3 -m bench.release run ../036-extra --core 4 --extend batch
```

Each prefix produces an index plus a directory per suite. The index covers the exact source revision and digests for the sample, build, counter and symbol files. A separate set of input fingerprints, [fixed before measurement](../bench/release.py), covers both byte streams, their lengths and repetition counts. The scalar digest is from the full interpreter and native cross-check. The stream and binary digests already agreed in both runs of 027 and 028 respectively. An input change requires a new comparison. The calculated evidence can be checked without running or trusting any stored executable.

```sh
python -m bench.release check ../036-a --repeat ../036-b
python -m bench.tables ../036-a-scalar --check
```

To audit published observations replace the parent directory in the check commands with `research/`. Neither frozen program order nor compiler versions are inferred from the current host when reanalyzing stored rows. Use the same checkout as the measurements to reproduce the original analysis code.
