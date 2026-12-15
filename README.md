# Axiom

Axiom is an experimental language for coding agents. Its research question is whether a small local model can solve more engineering tasks by handing precise decisions to a compiler. The frontier comparison and full performance targets are **unmeasured**.

## Start

Use CPython 3.13 in a virtual environment on x86-64 Windows or Linux. For native builds install the MSVC x64 C++ build tools and Windows SDK or a Linux C toolchain with `cc`. From the repository root run

```sh
python -m pip install ".[dev,verify,native]"
axc docs start --json
axc check examples/midpoint.ax --json
axc run examples/midpoint.ax 0 4294967295 --json
axc verify examples/midpoint.ax --json
axc demo midpoint --json
axc solve examples/coverage.ax --preserve examples/selection.ax --json
axc build examples/retry.ax -o retry.exe
./retry.exe 9 20
python -m unittest discover -s tests -v
```

The midpoint is `2147483647`. The [synthesis example](research/005-synthesis.md) adds an eligibility rule while keeping every old decision that still satisfies it. The standalone retry program prints `20`. Use a fresh output name on subsequent builds. After installation these commands work offline. The interpreter and type checker also run from source with `python -m axiom` and no dependencies.

[Agent entry point](docs/agent/start.md) · [Semantics](spec/scalars.md) · [Evidence](research/scorecard.md) · [Evaluation](eval/README.md) · [Native benchmarks](bench/README.md) · [Decisions](DECISIONS.md) · [History](CHANGELOG.md)

## Status

The development build checks pure scalar definitions, proves contracts with Z3 and emits x86-64 executables through LLVM. Both examples pass full-domain verification. A typed body may still fail its contract.

On [40 new public scalar tasks](research/003-results.md), local Qwen3 4B passed 11 using Axiom's mathematical translation and 4 using ordinary checked arithmetic on the same answers. A Python replay passed the same 11. A separate conventional control recovered 17 after a wrapper fix. These are development results. No frontier comparison has run.

On [five scalar kernels](research/004-scalar.md), verified programs compiled by Axiom took 0.949× matched optimized Rust kernel time on one Linux x86-64 system. The experiments cover development workloads only.

[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md). No license has been selected. No additional permission to use, modify or redistribute is granted here.
