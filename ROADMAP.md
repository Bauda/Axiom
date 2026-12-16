# Research roadmap

**16 December 2026** · [Working build](README.md#start) · [Measured results](research/scorecard.md) · [Decisions](DECISIONS.md)

Axiom can build and check programs. We still need evidence that its tools let an inexpensive model solve more engineering tasks at lower total cost. Separate three questions in every result. Did the model select the intended behavior? Did the checks enforce the stated constraints? How much work did execution require?

## Next tests

| Unresolved question | Next discriminating test | Decision |
| --- | --- | --- |
| Can an agent complete a feature while preserving two older APIs? | [044](research/044-design.md) compares ordinary Python and Rust, manual and assisted Axiom, smaller context and an independent Python migration tool. | Separate gains over ordinary editing from gains over purpose-built tools. Check every compatibility result and client output. |
| Can we recover the intended call without presenting a long menu? | [035](research/035-results.md) found only 22/40 correct menus. [053](research/053-design.md) tests whether names from a partial expression guide a new search better than the first passing option. | Use previous tasks for diagnostics. Require a new comparison on fresh applications before changing the agent default. |
| Can a cheap probe reduce wasted fitting? | [052](research/052-design.md) compares two solver strategies and early quantification on sparse windows. | Preserve every previous success. Reject gains that come from an expanded budget or a single exceptional measurement. |
| Does one revision reach Rust-class speed and memory? | [036](research/036-design.md) repeats all 56 settings in two clean checkouts and extends noisy suites. | Require all workloads and correctness gates. Investigate individual ratios above 1.25 even if aggregate ratios pass. |
| Can a fresh agent use a later installation? | Recheck discovery, editing, diagnosis, verification and an upgrade from empty workspaces. [011](research/011-results.md) has only eight distinct repairs. | Measure first-attempt and final behavior, context, documentation use and failed edits. Keep the independent behavior check. |
| Can the system meet a strong frontier baseline? | The [hosted runner](research/045-hosted.md) has offline checks. The [power calculation](research/025-planning.md) estimates the scale of a comparison. | Freeze independent tasks, model versions, budgets and recovery rules before opening any holdout. Require a second fresh cross-family replication for an advantage claim. |

## Boundaries

Current [scalar and module](spec/modules.md), [stream](spec/flows.md) and [batch](spec/batches.md) programs have separate, bounded capabilities. A complete proof is relative to their declared interfaces and the compiler's assumptions. The [native backend](spec/native.md) and host adapters are checked by tests. They have no end-to-end compiler correctness proof.

The repository contains public development tasks. It does not contain a secret test suite. Live hosted quality, comparative cost per accepted task and a replicated language advantage are unmeasured. Use [the release checks](CHECKS.md) for a candidate build and [the installed reference](docs/agent/start.md) for actual language features.
