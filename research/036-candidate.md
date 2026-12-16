# Release checks for 0.1.0.dev31

**16 December 2026** · [Source](https://github.com/Bauda/Axiom/tree/d1eea9868fb241defff6c021389dc38c1e939666) · [Candidate CI](https://github.com/Bauda/Axiom/actions/runs/49725714356) · [Native measurements](036-results.md) · [Cold repairs](054-results.md) · [Fidelity results](036-fidelity.json)

This is a research preview for x86-64 Windows and Linux. It predates the development changes on main. Use the pinned revision when checking these numbers. Back up workspaces before upgrading. No production guarantee or project license grant accompanies the preview.

## Package

[GitHub prerelease](https://github.com/Bauda/Axiom/releases/tag/v0.1.0.dev31) · [Wheel](https://github.com/Bauda/Axiom/releases/download/v0.1.0.dev31/axiom_axc-0.1.0.dev31-py3-none-any.whl) · [Checksums](https://github.com/Bauda/Axiom/releases/download/v0.1.0.dev31/SHA256SUMS)

The remote tag resolves to `d1eea9868fb241defff6c021389dc38c1e939666`. Both public downloads matched the local artifacts byte for byte. The [evidence checks](https://github.com/Bauda/Axiom/actions/runs/49737537552) ran on both platforms.

Two independent fresh builds of the committed source produced the same 192,451-byte file, `axiom_axc-0.1.0.dev31-py3-none-any.whl`, SHA-256 `c3616084ec6208f8016dc0ea677d8526aa82f95773978be5d0208a8228366160`. The build environment used CPython 3.13.7 on Windows, uv 0.12.5 and setuptools 84.2.1. The checks compared the Git archive and wheel file list, entry point, source bytes, package version, file sizes and RECORD hashes. See [the build steps](../CHECKS.md#candidate-wheel) for the repeated offline build with a primed dependency cache.

A clean minimal install exercised the interpreter and missing solver path. A separate install with the verification and native dependencies exercised the [installed examples](../tools/package.py). A third isolated environment also ran the examples from the verified wheel and checked all 253 reference records. The installed reference digest was `7e7ff4a3750baac1f6a9015e1b15a8b00f7b521dccf863220f98d81e3dee62fa`. The cold study used that wheel. The 12 new repairs exposed remaining interface and semantic failures. Review published changes independently.

## Wider candidate checks

Both clean checkouts used the same compiler commit. Host packages were CPython 3.13.7 on Windows and 3.12.3 on Ubuntu 24.04.3 under WSL2. Both used llvmlite 0.46.0 and z3-solver 4.15.4.0. Linux used GCC 13.3.0 and Rust 1.90.0. Windows used MSVC x64. These are correctness checks outside the timed comparison.

| Check | Windows | Linux | Result |
| --- | ---: | ---: | --- |
| 256 generated scalar programs | 443,850 evaluations | 443,850 | Zero unknowns and mismatches at guarded O0, guarded O3 and simplified O3 |
| 96 generated state transitions | 296,064 native records | 296,064 | All 96 mutations rejected per system, zero differences |
| Three maintained service applications | 180,228 comparisons | 180,228 | Same 60,076 records, matching input and output digests, three wrong variants detected per system |
| Full UTF-8 set | 2,399,746 comparisons | 2,399,746 | Same 1,199,873 records and 1,130,522 accepted, zero mismatches |
| Extra UTF-8 edges | 15,022 comparisons | 15,022 | All 7,511 records matched at both optimization levels |
| Generated binary programs | 510 batches, 25 programs | 2,040 batches, 100 programs | Every mutation rejected, zero differences |
| Binary edge inputs | 288 native runs | 288 native and 64 Rust | Same fixture digest for 96 datasets, zero differences |
| Instrumented service drivers | Unmeasured | 375,771 replies per level | Outputs agreed at O0 and O3 |

The initial extra Windows scalar command stopped at a missing Unix tool before it could compare an output. The candidate's test runner assumes `objcopy` and `cc`. A [portable driver](https://github.com/Bauda/Axiom/blob/1cad6d4f42c070d3874356ee1d0b5ffeaafd77aa/bench/differential.py) now links one original object at a time through the standard compiler linker. The Windows result above uses that external test driver with the pristine candidate package, same seeds and the same three modes. A [deliberate mismatch](../tests/test_differential.py) checks that the driver returns the counterexample. Both platforms are now in [CI](https://github.com/Bauda/Axiom/actions/runs/49736447984).

The sanitizers cover C drivers and linked C helpers compiled with instrumentation. LLVM-generated objects and Rust objects retain their ordinary code generation. Differential testing exercises observed behavior and can miss unexercised bugs. A solved proof covers the stated language obligations under the assumptions in the [semantics](../spec/scalars.md), with independent checks at native boundaries. It does not establish that a customer's request was fully captured.

## Reproduce

After [installing the toolchain](../CHECKS.md) run the following in a fresh checkout of the candidate. Keep the wide and timed jobs separate. On Windows substitute the command below for the first line and use `python` as appropriate.

```sh
python3 -m bench.differential --programs 256 --seed 360617 --inputs 512
python3 -m bench.transition_fuzz --programs 96 --seed 360623 --events 1024
python3 -m bench.verify_apps --seed 360637
python3 -m bench.utf8 --full
python3 -m bench.utf8 --edge
# Linux
python3 -m bench.batch_fuzz --programs 100 --seed 360629 --records 4096 --sanitize
python3 -m bench.batch_edges --rust --sanitize
python3 -m bench.flow_sanitize
```

For Windows put the absolute path to the [external differential script](https://github.com/Bauda/Axiom/blob/1cad6d4f42c070d3874356ee1d0b5ffeaafd77aa/bench/differential.py) in `$Driver`. Use a separate PowerShell session from the clean candidate root with its Python dependencies active.

```powershell
$env:PYTHONPATH = (Get-Location).Path
python -P $Driver --programs 256 --seed 360617 --inputs 512
python -m bench.batch_fuzz --programs 25 --seed 360629 --records 4096
python -m bench.batch_edges
```

Compare outputs with [the recorded summaries](036-fidelity.json). Differences in binary sizes or object identities across hosts are expected. Exact output and verdicts are required.
