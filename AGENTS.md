# Compiler contributors

Run `python -m pip install ".[dev,verify,native]"` in an isolated Python 3.13 environment with MSVC or cc. Before submitting run `ruff format --check .`, `ruff check .`, `python -m unittest discover -s tests -v` and `axc demo retry --json`. Workspace transactions live in `axiom/store.py`. Never trust a stored proof to approve new content. Keep default tests offline. A skipped backend is a release blocker.

The frontend lives in `axiom/parse.py`, canonical nodes in `axiom/core.py`, and the independent execution oracle in `axiom/evaluate.py`. Preserve the distinction between typed, tested and proved. Any behavior change needs an adversarial test, an update to [the semantics](spec/scalars.md) and a reachable [agent record](docs/agent/start.md). The installed card derives its operator inventory from the compiler. Update `axiom/topics.py` and `axiom/repairs.py` alongside the feature, regenerate `docs/agent/coverage.json` with `python -m axiom.reference`, then run `python -m unittest discover -s tests -p test_reference.py -v`.

For distribution checks see [the release procedure](CHECKS.md). Test the installed command outside the source tree with `python -m tools.package`. It reads examples and package identity from HEAD.

Keep private tasks, logs, weights, credentials and local state out of commits. Never use hidden cases to choose a candidate. Record dated, scoped measurements with reproduction commands. Keep documentation for application agents separate from these instructions.
