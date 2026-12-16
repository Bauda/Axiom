# 060 · Can a smaller common case close the stream decoder gap?

**16 December 2026** · Native experiment design · [Candidate results](036-results.md) · [Wire format](../spec/flows.md) · [Reference Rust](../bench/streams/parse.rs)

The 4,096-event local alerts feed took 1.176× and 1.180× matched Rust time in two checkouts. The state transition alone was faster than Rust. On the second checkout Axiom also executed more instructions per frame on the large local feed. The optimized Linux alerts object at dev35 retains seven decimal-reader calls. In a static probe LLVM emitted 742 bytes of frame code plus a 189-byte shared reader. Asking it to inline every reader grew the frame to 1,766 bytes. This could cost more than it saves. The [LLVM function attribute](https://releases.llvm.org/20.1.0/docs/LangRef.html#function-attributes) changes optimization preferences. Inspect the emitted object as well as the request.

## Variants

Compare five builds. Use the same proved applications, x86-64 target, C caller and wire protocol, same compiler and optimization flags as the service suite in 036. Keep both Rust implementations unchanged. No mock instructions or subtractions from the measured user path.

1. **Current** is dev35 with the original scalar decimal helper.
2. **Inline** asks LLVM to inline that entire reader, changing only one function attribute.
3. **Single** checks one digit and the correct field terminator at the call site. Longer fields use the unmodified reader. Do not speculatively read a second byte at end of frame. Validate that the result fits the field. Check schema, frame limit, UTF-8, state constraints and effect order as before.
4. **Matched** is the existing scalar Rust baseline with release checks.
5. **Idiomatic** uses the standard Rust conversions where applicable.

Predict that Inline reduces the geometric mean of the four alerts frame times by at least 5% with an upper paired 95% bound below one against Current. The one-digit shortcut could avoid enough calls to reduce the code growth. Check all programs for regressions.

## Promotion

A candidate must pass every behavioral check before timing. Require an alerts frame ratio at most 0.95 and an upper paired bound below one against Current. Require the 4,096 local alerts frame ratio at most 1.10 against Matched. Across all service settings require frame, transition and process geometric means at most 1.03 against Current, process peak RSS geometric mean at most 1.05 and no individual frame slowdown over 1.10. Keep the existing release ceilings against matched Rust. Investigate any individual ratio over 1.25. Prefer Inline if both qualify unless Single's alerts frame geometric mean is at least 3% faster than Inline with an upper bound below one. This is a development selection on known workloads. Confirm a selected change in a separate clean checkout before adoption.

## Collection and checks

* Verify the preexisting service suite and compare complete outputs for every workload. Add independent malformed decimal tests for empty fields, signs, separators, leading zeros, truncated inputs, non-ASCII and out-of-range numbers in multiple positions. Cross the Boolean, byte and word boundaries, malformed suffixes and schema errors. Verify error precedence and unchanged state after a failed frame. Test the optimized and guarded paths. Keep rejected cases. A mismatch stops the comparison.
* Use all four programs, both distributions, both sizes and every applicable stage from [the existing design](../bench/streams/run.py). Check all output digests on every sample. Measure one warmup per cell and 32 randomized interleaved rounds pinned to the same virtual CPU. No concurrent inference, grading or builds on the measurement host. Do not discard outliers or extend after seeing results.
* Publish the raw counts, text sizes, commands, exact environment and complete tables. For each stage give geometric means and paired percentile intervals over 5,000 resamples of whole rounds with seed 600217. Use the same seed for schedule generation. Include median and p95 latency, process peak RSS, larger code and build cost. The single-host observations serve as a mechanism test. They do not update the full 036 release comparison.
