# 028 · Sensitivity to time between clock reads

**16 December 2026 · Post hoc diagnostic** · [Original protocol](024-design.md) · [Initial run](028-opt/README.md) · [Required repeat](028-replica/README.md)

After the two fixed 40-round runs the 524,288-item repeated-value sorting kernel still had an upper to lower interval ratio over 1.35 against matched Rust. There are several clusters of times in all implementations. The registered comparison remains the result of record.

Test whether the timing window contributes to this uncertainty. Use the same binaries where possible, checking and reporting all kernel digests as well as input and output hashes. Use one fresh process per measurement, one untimed warmup and either one or 16 timed calls. Shuffle both window lengths and all three implementations within each of 40 rounds with seed 284571. Check the returned sequence after each measurement. Compute geometric mean ratios within each window, resampling rounds 5,000 times at the same seed. Report both, even if the second interval remains wide. This tests amortization and steady execution together. It cannot establish the cause of the variation.

Run `python3 -m bench.batches.repetition ../repeated.csv --collect --core 4` from the repository root with the Linux benchmark toolchain. Pass the file without `--collect` to reanalyze it.

## Measurements

[All 240 samples](028-window.csv) matched the expected input and output fingerprints. The kernel was rebuilt for this diagnostic at [ab406aa](https://github.com/Bauda/Axiom/tree/ab406aae0c5ec255e8ed35b78ef0d713e1c2e979). No compiler or benchmark kernel source changed between runs.

| Calls per clock window | Axiom median ms/call | Matched median | Idiomatic median | Axiom / matched [95%] | Axiom / idiomatic [95%] |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1.221 | 1.121 | 4.428 | 1.042 [0.917, 1.187] | 0.390 [0.340, 0.449] |
| 16 | 2.527 | 2.521 | 4.430 | 1.069 [0.901, 1.280] | 0.519 [0.463, 0.580] |

The paired p95 ratio against matched Rust was 1.920 with one call and 2.713 with 16. The longer window increased median time per call in both repeated-value implementations. It did **not** resolve the uncertainty. The idiomatic Rust median barely moved. The between-window shift rules out a simple explanation involving a fixed cost at the clock boundaries alone. These observations cannot isolate frequency, scheduling or memory effects.

Reanalysis with `python -m bench.batches.repetition research/028-window.csv` reports differing program hashes. Axiom matched the original artifact. Both Rust binaries embedded the new source location. In a separate rebuild, passing `--remap-path-prefix=NEW_ROOT=ORIGINAL_ROOT` to rustc reproduced both full hashes from [the first run](028-opt/builds.json) and [the replica](028-replica/builds.json). Running `objcopy --dump-section .text=FILE` on both sets gave these identical SHA-256 digests for the instructions.

| Kernel | SHA-256 of .text |
| --- | --- |
| Axiom | `8f48283acfff6ee4cd45ccc6119e48bb4f7ade0b60dec9726f245f1a0213f991` |
| Matched | `6bcf4e68f93790d6508e906a01e19209ae4b95ac9b6e2034748adb6907b4b3c0` |
| Idiomatic | `315e25bcdef8299334c27f848fc63fd56c408e261a72660862a299bea4f85aac` |

For future profiles, collect per-call distributions within the same process, then vary data placement and compare with a bare-metal machine. Keep this investigation separate from the published ratios.
