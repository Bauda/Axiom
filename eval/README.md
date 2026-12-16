# Evaluation

## Independent command judge

Use Ubuntu 24.04 on x86-64 with unprivileged user namespaces, Python 3.12, [bubblewrap](https://github.com/containers/bubblewrap) 0.9 or newer, libseccomp 2 and prlimit. Install the project with its verify and native extras for the native boundary test. Set `BWRAP` to an absolute, trusted executable when it is outside PATH. The Rust test needs a standalone Rust 1.90.0 toolchain, cc and GNU ld.

```sh
python3 -m unittest eval.test_judge -v
python3 -m eval.judge eval/fixtures/debit.json
```

The example manifest names a public task, one relative candidate file, language (`python` or `native`) and wall deadline in seconds. A native candidate uses the scalar batch ABI. The trusted parent owns the manifest, candidate path and independent oracle. It sends a batch of public inputs, retains expected outputs, compares every line and emits one JSON result. Exit 0 means pass, 5 means candidate failure, 4 means infrastructure failure. The [conventional control](fixtures/debit.py) and a native Axiom implementation both pass. Tests cover incorrect subtraction, a crash, timeout, excessive output and denied resources.

## Boundary and limitations

Run the judge as an ordinary Linux user in a disposable evaluation environment. Each command gets private user, network, IPC, PID and mount namespaces, no capabilities, a cleared environment, read-only candidate and system libraries, no home, grader, host root or proc mount, a syscall allowlist, capped CPU and address space, 2 MiB output and a wall timeout. It requires the sandbox. Never treat an infrastructure error as a candidate pass. The model worker has no shell or file tools and stops when the trial exits.

This is a defense-in-depth development runner, with the kernel, system libraries, bubblewrap and compiler in its trusted base. It has not been independently audited. It is not designed for hostile multi-tenant code. No secret cases are shipped. A hidden study would additionally require independently curated tasks and isolation of build stages for untrusted conventional code.

## Model studies

- [First reference-card trial](../research/001-first-contact.md) with a pinned local model and frozen public inputs.
- [Projection study](../research/002-projections.md) with constrained decoding and paired arithmetic lowerings.
- [Prospective 40-task design](../research/003-design.md) with local conventional controls. The Linux Rust adapter compiles in disposable namespaces and links with GNU ld. The build sandbox needs threads and a private writable output directory. Execution uses a separate restricted sandbox.
- [Results and conventional wrapper defect](../research/003-results.md). Recompute with `python -m eval.analysis research/003-attempts.csv` from the root.
- `python -m eval.report TRIAL_DIR NEW_CSV` exports outcomes, token usage and request times for these smoke experiments. Review the CSV before publishing. Keep the trial directory private and outside the checkout.

## Public synthesis study

Run `python3 -m eval.contracts run ../contracts.csv` in the same Linux environment as the judge. Recompute the table without executing candidates via `python3 -m eval.contracts report research/005-observations.csv`. Read the [design and limitations](../research/005-synthesis.md).

## Prospective change comparison

See [007](../research/007-design.md) before generating any answers. `python -m eval.trial plan` shows calls, limits and exclusions. `python -m eval.fixture` checks the offline protocol with a clearly labeled fake output. The tests reject it as experimental evidence. Keep the complete trial, including private logs and request data, outside Git.

## Decoding policies

`python -m eval.trial --study decoding plan` estimates the [008 development ablation](../research/008-design.md). It uses the same admitted change tasks. The frozen revisions in each report identify the exact compiler, prompts and eligibility rules for reproduction.

Study 008 has an infrastructure failure. The [diagnostic report](../research/008-results.md) is deliberately ineligible. Run `python -m eval.attrition research/008-incomplete.csv` for intact views. A separate replay of complete Python answers uses `python3 -m eval.transfer TRIAL NEW_CSV` in the Linux judge environment.

## Installed cold clients

[Study 009](../research/009-design.md) uses two isolated installations and a process per transaction. Run `python -m eval.cold plan` for the budget and `python -m eval.cold admit` to check every failing draft. All scored conversations use the ordinary offline agent protocol. Recompute the [results](../research/009-results.md) with `python -m eval.cold compare research/009-attempts.csv`.

## Repeated input changes

[Study 014](../research/014-results.md) tests partial updates against ordinary Python, Rust and matched Python controls. Use the frozen revision for a new run. Recompute the paired estimates with `python -m eval.trial --study reapply compare research/014-attempts.csv` and the distinct generation totals with `python -m eval.session_report research/014-attempts.csv`. The latter accepts `--private TRIAL` for sealed session totals and whole-board samples, where available. Hardware telemetry is descriptive. It cannot establish the incremental cost of solving a task.

For new local sessions, disable idle slot retention and the server RAM cache. [Probe 018](../research/018-cache.md) measures the additional memory consumed when prompt token reuse is disabled but idle storage is left on. Confirm the settings against the exact runtime before comparing other builds.

## Stateful policy edits

[Study 020](../research/020-design.md) separates locating a decision, generating replacements, showing contrasting histories and verifying the selected program. Run `python -m eval.trial --study policy plan` from the repository root. Generation uses only the public programs, observations and frozen assistance. The transition oracles and targets are loaded for admission and grading.

The [014 diagnostic replay](../research/021-replay.md) checks all original receipts and external behavior after compiler changes. Run `python -m eval.reapply_replay research/021-replay.csv` for the public summary. Replays are ineligible for primary comparisons.

## Hosted comparisons

[Provider adapters and spend controls](frontier/README.md) include an offline [power and price scenario](../research/025-planning.md). Use `python -m eval.frontier.plan power` and `python -m eval.frontier.plan plan`. Neither command can transmit a task. The [044 hosted comparison](../research/045-hosted.md) has its own offline planning command `python -m eval.frontier.campaign plan` and a separate operator-gated runner. Live billing and frontier outcomes are unmeasured.

## Independent agent language

The [Marv control](marv/README.md) builds a pure policy transition in a separate Linux namespace. Its [equivalence gate](../research/030-marv.md) covers the initial 020 applications and all 40 reference changes.

## Review of ranked proposals

[Study 031](../research/031-design.md) compares ranked, shuffled and constrained choice on ten new applications with located Python, Rust and Marv. Run `python -m eval.trial --study review plan`. Native grading uses the pinned [Marv release](marv/README.md) in addition to the conventional judge. Recompute the [results](../research/031-results.md) with `python -m eval.trial --study review compare research/031-attempts.csv`. Use `python -m bench.positions` to audit every displayed position.

## Interactive API composition

[Study 035](../research/035-design.md) measures six conditions on ten existing projects. Run `python -m eval.rewire.run plan` on the frozen revision. The local model can see public test and compiler feedback in between turns. A separate judge grades only after all conversations are sealed. The [results](../research/035-results.md) include a [post-capture judge correction](../research/035-design.md#post-capture-grading-interruption) for a Python output failure. Reanalyze the public records with `python -m eval.rewire.report research/035-attempts.csv`.

## Replaying direct edits

[037](../research/037-results.md) checks absolute distances on 360 archived responses with a new compiler. [038](../research/038-results.md) tests whether an unverified expression can predict which of several safe edits was intended. Run `python -m eval.drafts.report research/038-scores.csv` to audit the fixed decisions. Both are known-answer diagnostics.

## Feature changes during migration

[Study 044](../research/044-design.md) compares preparing two adapters automatically with asking the same local model to edit all three functions. Run `python -m eval.upgrade.run plan` from the frozen source tree. Public feedback includes compatibility checks and two feature examples. Each full grade requires both the old interface and the new behavior. Exhaustive Python search is a separate control.

[Study 056](../research/056-design.md) pairs each ordinary editor's first visible reply with predetermined assisted edits. An independent Python enumerator gets the same public signatures and examples. Use `python -m eval.sketches.run plan` in the frozen checkout. Run `eval.sketches.choose` after generation and before `eval.sketches.grade`. A partial set of decisions cannot be scored.

## Scoring requests given edits

[Study 061](../research/061-design.md) compares a compiler ranking with the likelihood a local model assigns to the original request given each edit. [Reproduction steps](reader/README.md) cover the offline scorer, the numerical checks and the separate grade process.

## One-condition language comparison

[Study 062](../research/062-design.md) gives Python, Rust, Marv and two Axiom presentations the same optional compiler recovery. [Run the five presentations](marv/README.md#model-comparison) using the existing trial commands with `--study language` and separate public decision and no-model stages.
