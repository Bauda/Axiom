# Axiom

Axiom is an experimental language and native compiler for coding agents. Give it a contract and it can find a missing expression, show an input that breaks an edit, or replace a library while checking every caller. It compiles to standalone x86-64 programs with LLVM. The compiler runs in Python.

**Can a small local model build more correct software by handing precise decisions to the compiler?** [Local experiments](research/scorecard.md) show mixed results. The frontier comparison remains unmeasured.

[Agent entry point](docs/agent/start.md) · [Examples](examples/) · [Evaluation](eval/README.md) · [Benchmarks](bench/README.md) · [Roadmap](ROADMAP.md) · [History](CHANGELOG.md)

**[Download the dev31 research preview](https://github.com/Bauda/Axiom/releases/tag/v0.1.0.dev31)** · [Build and correctness checks](research/036-candidate.md) · [Installed repair study](research/054-results.md). The preview pins the measured compiler. The commands below use the checked-out revision.

## Start

Use CPython 3.13 in a virtual environment on x86-64 Windows or Linux. For native builds use MSVC x64 C++ build tools with a Windows SDK or a Linux C toolchain with `cc`. From the repository root run

```sh
python -m pip install ".[dev,verify,native]"
axc docs start --json
axc run examples/midpoint.ax 0 4294967295 --json
axc verify examples/midpoint.ax --json
axc demo retry --json
```

The midpoint is `2147483647`. The retry demo goes from a failing check to a verified repair and compares the resulting native executable with the interpreter. For a standalone build, use a fresh output name.

```sh
axc build examples/retry.ax -o retry.exe
./retry.exe 9 20
```

Expect `20`. These commands work offline after installation. The interpreter and type checker also run from source with `python -m axiom` and no dependencies. Use `axc docs search "safe integer arithmetic" --budget 400 --json` to find the installed reference. See the [submission tests](AGENTS.md) and [distribution checks](CHECKS.md).

## Using existing functions

Try these commands from the repository root. Add `--json` last for structured output. An operation that proposes a change leaves the input intact.

| Task | Command and expected behavior |
| --- | --- |
| [Fill a missing calculation](research/033-results.md) | `axc module compose examples/layout-gap.axm layout.border -o layout.axm` finds two library calls. `axc module run layout.axm 4` returns 40. |
| [Resolve an ambiguity](spec/modules.md#choose-between-calls) | `axc module suggest examples/rows.axm view.limit examples/rows.json` lists verified calls that pass the examples and inputs that tell them apart. |
| [Check a refactor](research/042-results.md) | `axc module compare examples/parcel.axm examples/parcel-refactor.axm` proves that two shipping calculations with different helpers produce the same entry results. |
| [Remove a dependency](research/043-results.md) | `axc module retire examples/points.axm loyalty --using points --as bridge` constructs replacements and checks every surviving routine. |
| [Supply new settings](research/051-results.md) | `axc module retire examples/timer.axm old --using new --as bridge --defaults` infers the cutoff of 900,000 milliseconds from the old duration check. |

The [scalar language](spec/scalars.md) checks fixed-width arithmetic and explicit contracts. [Modules](spec/modules.md) add typed calls and bounded tail recursion. [Workspaces](spec/workspaces.md) keep immutable definitions, audited revisions and rollback. [Editing sessions](spec/sessions.md) expose scoped operations to an agent. A proved change can still miss a requirement that was never specified.

## Stateful streams

The [running totals example](examples/flows/totals.axf) decodes UTF-8 records and updates checked per-key state. The binary consumes tab-separated records with an LF terminator. Run once with a fresh output name on PowerShell or a POSIX shell.

```sh
axc flow build examples/flows/totals.axf -o totals.exe
python -c "import subprocess; print(subprocess.check_output(['./totals.exe','--stdio'],input=b'1\t2\t7\tblue\n1\t2\t5\tgold\n').decode())"
```

The second line reports success, a sum of 12, two observations, a maximum of 7 and four Unicode scalar values. State lives in that process. The [application guide](examples/flows/README.md) also covers a versioned key-value map and a synthetic alert outbox with leases and cancellation. An [owner-held journal](spec/journal.md) can replay those programs across restarts. See [flow guarantees](spec/flows.md) and [protocol changes](spec/flows.md#preserve-a-protocol).

## Binary sequences

Run `axc batch sample examples/batches/readings.axb --json`. A [batch program](examples/batches/README.md) can decode fixed-width integers, filter or transform them, maintain a running value, sort, group or reduce them and encode the result. The compiler checks element formulas, accumulator invariants and wire ranges. See [batch semantics](spec/batches.md).

## Status

These are development studies on one machine. Each model row uses local Qwen3 4B. See the [evidence ledger](research/scorecard.md) for costs, paired intervals, negative findings and replication commands.

| Question | Observation |
| --- | --- |
| [Can an unfamiliar agent repair a program?](research/054-results.md) | Repeating the goal solved 2/12 fresh repairs and 7/8 repeats on the installed candidate. Eight of ten commits on fresh tasks missed the requirement. |
| [Can it make stateful changes?](research/031-results.md) | Ranked review solved 16/120 versus 19 with located Python. [Earlier plain edits](research/014-results.md) lost to Python by 17.5 points [6.7, 28.3]. |
| [Can it combine library calls?](research/035-results.md) | Menu review solved 31/120 versus 26 in Python and 30 in Rust. The Python difference was +4.17 points [−14.17, +21.67]. Concrete questions solved 15. The judge required a [grading correction](research/035-design.md#post-capture-grading-interruption). |
| [How fast are the executables?](research/036-results.md) | Two fresh dev31 builds across 56 settings took 0.988× and 0.995× matched Rust kernel time, 0.970× and 0.967× process time and 0.907× peak memory. The slowest individual ratio was 1.187×. |

[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Decisions](DECISIONS.md). No license has been selected. No additional permission to use, modify or redistribute is granted here.
