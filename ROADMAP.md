# Research roadmap

**16 December 2026** · [Working build](README.md#start) · [Measured results](research/scorecard.md) · [Decisions](DECISIONS.md)

Axiom can build and check programs. We still need evidence that its tools let an inexpensive model solve more engineering tasks at lower total cost. Separate three questions in every result. Did the model select the intended behavior? Did the checks enforce the stated constraints? How much work did execution require?

## Next tests

| Unresolved question | Next discriminating test | Decision |
| --- | --- | --- |
| Can an agent complete a feature while preserving two older APIs? | [044](research/044-design.md) compares ordinary Python and Rust, manual and assisted Axiom, smaller context and an independent Python migration tool. | Separate gains over ordinary editing from gains over purpose-built tools. Check every compatibility result and client output. |
| Can the model express its plan in a familiar language? | In [053](research/053-results.md) Python drafts helped choose 45/120 working programs. [056](research/056-design.md) compares selection on new programs with Python, Rust and automated Python search. | Separate the value of the model's sketch, the component search and verification. |
| Can a better review recover useful edits? | [059](research/059-results.md) gained nine correct choices but missed the statistical threshold. [061](research/061-design.md) scores the likelihood of each change request given a candidate and its exact effects. | Keep the current ranking unless the new reader beats it after accounting for time and application-level uncertainty. |
| Does recovery transfer across languages? | [062](research/062-design.md) compares public-example recovery in Python, Rust, Marv and two Axiom notations. | Test whether search helps the model, whether another language shares the gain and whether the model adds value over search alone. |
| Can the service decoder close its gap? | [036](research/036-results.md) passed both aggregate runtime gates. The 4,096-event local alerts frame took 1.180× matched Rust time in the second checkout. [060](research/060-design.md) freezes three alternatives. | Retain exact error precedence and replay the whole stream suite twice before replacing the default. |
| Will a fresh agent correct a mistake once the proof passes? | In [057](research/057-results.md) six observations exposed 14/15 incorrect repairs. [058](research/058-admission.md) has 24 fresh exercises. | Measure the effects of the examples and a separate reminder to review the edit. |
| Can the system meet a strong frontier baseline? | The [hosted runner](research/045-hosted.md) has offline checks. The [power calculation](research/025-planning.md) estimates the scale of a comparison. | Freeze independent tasks, model versions, budgets and recovery rules before opening any holdout. Require a second fresh cross-family replication for an advantage claim. |

## Boundaries

Current [scalar and module](spec/modules.md), [stream](spec/flows.md) and [batch](spec/batches.md) programs have separate, bounded capabilities. A complete proof is relative to their declared interfaces and the compiler's assumptions. The [native backend](spec/native.md) and host adapters are checked by tests. They have no end-to-end compiler correctness proof.

The repository contains public development tasks. It does not contain a secret test suite. Live hosted quality, comparative cost per accepted task and a replicated language advantage are unmeasured. Use [the release checks](CHECKS.md) for a candidate build and [the installed reference](docs/agent/start.md) for actual language features.
