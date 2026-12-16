# Axiom

Axiom is an experimental language for coding agents. Its research question is whether a small local model can solve more engineering tasks by handing precise decisions to a compiler. The frontier comparison and full performance targets are **unmeasured**.

## Start

Use CPython 3.13 in a virtual environment on x86-64 Windows or Linux. For native builds install the MSVC x64 C++ build tools and Windows SDK or a Linux C toolchain with `cc`. From the repository root run

```sh
python -m pip install ".[dev,verify,native]"
axc docs start --json
axc docs search "safe integer arithmetic" --budget 400 --json
axc check examples/midpoint.ax --json
axc run examples/midpoint.ax 0 4294967295 --json
axc verify examples/midpoint.ax --json
axc module run examples/parcel.axm 255 --json
axc module compose examples/layout-gap.axm layout.border --json
axc flow sample examples/flows/totals.axf --json
axc batch sample examples/batches/readings.axb --json
axc demo midpoint --json
axc solve examples/coverage.ax --preserve examples/selection.ax --json
axc build examples/retry.ax -o retry.exe
./retry.exe 9 20
python -m unittest discover -s tests -v
```

The midpoint is `2147483647`. The [synthesis example](research/005-synthesis.md) adds an eligibility rule while keeping every old decision that still satisfies it. The standalone retry program prints `20`. Use a fresh output name on subsequent builds. After installation these commands work offline. The interpreter and type checker also run from source with `python -m axiom` and no dependencies.

[Agent entry point](docs/agent/start.md) · [Semantics](spec/scalars.md) · [Modules](spec/modules.md) · [Stateful streams](spec/flows.md) · [Binary sequences](spec/batches.md) · [Workspaces](spec/workspaces.md) · [Edit sessions](spec/sessions.md) · [Evidence](research/scorecard.md) · [Evaluation](eval/README.md) · [Native benchmarks](bench/README.md) · [Decisions](DECISIONS.md) · [History](CHANGELOG.md)

## Using existing functions

In [the layout draft](examples/layout-gap.axm), a missing function has to provide eight pixels per column plus one column of padding. `axc module compose` finds two library calls and verifies every caller. Add `-o layout.axm` to save a new document and run `axc module run layout.axm 4` to get 40. [The study](research/033-results.md) covers 80 variations of 20 supplied contracts. See [component search](spec/modules.md#component-search) for limits.

When the specification leaves several possibilities, try `axc module suggest examples/rows.axm view.limit examples/rows.json --json`. A view with three rows fits either limit. Should a view with five show four or five? [Choose a result](spec/modules.md#choose-between-calls) and check an explicit edit with `axc module connect`. The [experiment](research/034-results.md) found more correct options without improving the first choice.

For a refactoring, run `axc module compare examples/parcel.axm examples/parcel-refactor.axm`. The two shipping calculations have different helpers but identical entry results. [Read the evidence](research/042-results.md) or run `axc docs get recipe.equivalence` to reproduce a change that slips past both versions' individual contracts.

To remove a dependency, run `axc module retire examples/points.axm loyalty --using points --as bridge`. The old program supplies the intended behavior. The compiler builds replacements, redirects all callers and verifies the entire result. Add `-o upgraded.axm` to save a new document. [The migration experiment](research/043-results.md) covers twenty examples with two library layouts each.

If the new function takes an extra argument, try `axc module retire examples/timer.axm old --using new --as bridge --defaults`. It [infers a cutoff](spec/modules.md#infer-new-settings) of 900,000 milliseconds from the old duration check. A [second search](research/051-results.md) recovered rare input windows missed by the [original method](research/046-results.md).

## Stateful streams

The [running totals example](examples/flows/totals.axf) decodes UTF-8 records and updates checked per-key state. Run `axc flow build examples/flows/totals.axf -o totals.exe` once. The binary consumes tab-separated records with an LF terminator. This example is portable across PowerShell and a POSIX shell.

```sh
python -c "import subprocess; print(subprocess.check_output(['./totals.exe','--stdio'],input=b'1\t2\t7\tblue\n1\t2\t5\tgold\n').decode())"
```

The second line reports success, a sum of 12, two observations, a maximum of 7 and four Unicode scalar values. State lives in that process. The [application guide](examples/flows/README.md) also covers a versioned key-value map and a synthetic alert outbox with leases and cancellation. An [owner-held journal](spec/journal.md) can replay those programs across restarts. Given a failing example, the compiler can [suggest changes to a decision](examples/flows/README.md#repair-an-expiry-rule) and show inputs where the choices differ. It can also [check schema changes](spec/flows.md#preserve-a-protocol) against existing histories before a journal upgrade. See the [stream format and guarantees](spec/flows.md).

## Binary sequences

A [batch program](examples/batches/README.md) can decode fixed-width integers, filter or transform them, maintain a running value, sort, group or reduce them and encode the result. The compiler checks element formulas, accumulator invariants and wire ranges. Use `axc docs get language.batch` to retrieve a complete example.

## Status

The development build checks pure scalar definitions, calls and bounded tail recursion, proves contracts with Z3 and emits x86-64 executables through LLVM. Both examples pass full-domain verification. A typed body may still fail its contract. In [cold-start trials](research/011-results.md), Qwen completed 4 of 8 new repairs using a live command menu and 0 of 8 with the full JSON protocol packet. The guide with a repeated request completed 5. Three of the plain guide's seven verified commits failed independent behavior checks.

On [40 public change requests](research/007-results.md), local Qwen3 4B passed 12 with Axiom's compact edit interface and 8 with ordinary compact Python. The paired interval includes zero. Python with the same automatic fallback passed 13. In an [incomplete follow-up](research/008-results.md), Python with bounded reasoning passed 25 on those same tasks. In a [new study with three runs per task](research/014-results.md), Axiom edits with an optional input-update helper passed 46 of 120 attempts. Ordinary Python passed 67. The paired difference was −17.5 percentage points [−28.3, −6.7]. On [40 stateful policy changes](research/020-results.md), suggestions with contrasting examples yielded 16/120 versus 12/120 for ordinary Python and 21/120 for Python with just the affected labels. In [follow-up compiler tests](research/029-results.md), first-choice accuracy rose from 5 to 26 on those same 40 requests, with a regression on larger service examples. On [40 fresh changes](research/031-results.md), the first suggestion solved 15. Across three seeds Qwen's review solved 16 of 120 attempts versus 19 using Python with the affected labels. No language advantage or frontier result has been established.

On [five scalar kernels](research/004-scalar.md), verified programs compiled by Axiom took 0.949× matched optimized Rust kernel time on one Linux x86-64 system. On [three stateful applications and a text kernel](research/027-results.md), they took 1.062× matched Rust time including frame decoding and 0.939× for complete processes. The [binary suite](research/028-results.md) averaged 0.985× matched Rust kernel time in two runs. Sorting repeated values still had a wide interval. The experiments cover development workloads only.

[Contributing](CONTRIBUTING.md) · [Distribution checks](CHECKS.md) · [Security](SECURITY.md). No license has been selected. No additional permission to use, modify or redistribute is granted here.
