# Verifying a build

Use a fresh checkout of the intended revision, CPython 3.13 on x86-64, a C toolchain as in [Start](README.md#start) and an isolated environment. The ordinary submission checks are in [AGENTS.md](AGENTS.md). CI also exercises these commands on both supported operating systems.

```sh
python -m pip install ".[dev,verify,native]"
python -m tools.package
```

This runs the installed CLI in an empty temporary directory. It compares package metadata, runtime and command versions with the committed project, checks the bootstrap, full migration history and exact reference coverage, runs scalar demos and a module, performs dependency and signature migrations from the installed recipes, verifies entry equivalence, builds both streaming and batch examples, checks their actual output bytes and tests denial without the required grant. Reinstall after an editable version change. A missing backend fails the check.

## Candidate wheel

Use a clean project revision. Prepopulate the uv cache with the pinned build backend and Python extras on the build host. Use a fresh destination.

```sh
uv build --wheel --out-dir dist/cache
uv pip install ".[dev,verify,native]"
python -m tools.package --build dist/candidate
```

The last step runs offline. It reads tracked compiler files from a Git archive at HEAD, sets the build timestamp to the commit timestamp and builds twice in separate fresh directories. Both wheel byte sequences must match. The check compares the exact package inventory and source bytes, entry point, version and each RECORD digest and length. It installs into a new environment without extras and checks the interpreter and missing-solver diagnostic. Then it installs the pinned verification and code generation extras and repeats the installed checks above. Only the tested wheel and its SHA-256 checksum go in the requested directory.

Record the exact commit, tool versions and digest. Reproducibility here means a repeated build under the same toolchain. A checksum can detect a change relative to a trusted copy. It establishes no authorship.

## Wider release checks

Require passing [CI](.github/workflows/check.yml) without skipped dependencies, a fresh checkout and the package checks above. On Linux run the [isolated judge checks](eval/README.md) with its actual system dependencies. Use the [benchmark instructions](bench/README.md) to exercise differential tests, invalid inputs, mutation and sanitizer runs, both optimized and guarded paths and timing on an isolated machine. Keep raw records outside the checkout. Publish scoped findings with adverse cases and unresolved gaps. A development preview must identify open research and performance gates explicitly.

Use the [combined benchmark](research/036-design.md) for a same-revision comparison. Run both checkout orders without inference and follow the extension rule for noisy suites. Compare compiler versions, Git revisions and toolchains across runs. Keep the application, input and ABI checks active. A single kernel or a mixture of historical builds cannot qualify the release.

The [dev31 report](research/036-results.md) includes two complete builds and the required extension. To check the published ratios against the raw data without timing a local machine, run

```sh
python -m bench.release check research/036-a --repeat research/036-b
python -m bench.release check research/036-more-batch
```

For an installed tool-use study see [054](research/054-design.md). The human-readable reference and machine-readable commands must come from the installed wheel under investigation.
