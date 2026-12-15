# Axiom

Axiom is an experimental language for coding agents. Its research question is whether a small local model can solve more engineering tasks by handing precise decisions to a compiler. The model comparison and native performance targets are **unmeasured**.

## Start

Use CPython 3.13 in a virtual environment on x86-64 Windows or Linux. From the repository root run

```sh
python -m pip install ".[dev,verify]"
axc docs start --json
axc check examples/midpoint.ax --json
axc run examples/midpoint.ax 0 4294967295 --json
axc verify examples/midpoint.ax --json
python -m unittest discover -s tests -v
```

The last input pair gives `2147483647`. After installation these commands work offline. The interpreter and type checker also run from source with `python -m axiom` and no dependencies.

[Agent entry point](docs/agent/start.md) · [Semantics](spec/scalars.md) · [Evidence](research/scorecard.md) · [Decisions](DECISIONS.md) · [History](CHANGELOG.md)

## Status

The development build checks, executes and verifies pure scalar definitions. Both examples pass full-domain verification. A typed body may still fail its contract. [The first local Qwen pilot](research/001-first-contact.md) solved 0/12 public tasks with the original reference card. Native output and interface experiments are in development.

[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md). No license has been selected. No additional permission to use, modify or redistribute is granted here.
