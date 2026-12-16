# 028 · Sensitivity to time between clock reads

**16 December 2026 · Post hoc diagnostic** · [Original protocol](024-design.md) · [Initial run](028-opt/README.md) · [Required repeat](028-replica/README.md)

After the two fixed 40-round runs the 524,288-item repeated-value sorting kernel still had an upper to lower interval ratio over 1.35 against matched Rust. There are several clusters of times in all implementations. The registered comparison remains the result of record.

Test whether the timing window contributes to this uncertainty. Use the same binaries where possible, checking and reporting all kernel digests as well as input and output hashes. Use one fresh process per measurement, one untimed warmup and either one or 16 timed calls. Shuffle both window lengths and all three implementations within each of 40 rounds with seed 284571. Check the returned sequence after each measurement. Compute geometric mean ratios within each window, resampling rounds 5,000 times at the same seed. Report both, even if the second interval remains wide. This tests amortization and steady execution together. It cannot establish the cause of the variation.

Run `python3 -m bench.batches.repetition ../repeated.csv --collect --core 4` from the repository root with the Linux benchmark toolchain. Pass the file without `--collect` to reanalyze it.
