# 045 · Hosted comparison on public migration tasks

**16 December 2026 · Development protocol and offline tests. No hosted results.** [Frozen local tasks](044-design.md) · [Dated prices, eligibility and limits](../eval/frontier/README.md) · [Broader study design](025-planning.md)

## Comparison

We can now test a funded hosted model on the [same public requests](044-public.json) as the local study. The primary comparison is local compact Axiom minus hosted Python. We selected Python in advance from earlier local evidence. Use the first provider on the [dated rate card](../eval/frontier/README.md#provider-contract). The optional controls matrix includes Python, Rust, compact Axiom and automated Python. Choose a single matrix before capture. The other provider on this same set can check transport and development behavior. Independent confirmation requires new projects.

Each condition uses all 40 requests from 20 applications with three fresh repetitions. Each job is bound to the corresponding local initial prompt, arm, application, task and repeat. Keep the relative order from 044. Local integers are **pairing labels** at hosted services. They do not control hosted sampling. Use [the same editor](../eval/upgrade/dialogue.py), public validation and [independent acceptance tests](../eval/upgrade/grade.py). Agents work in the same constrained edit interface. This is a requirements comparison on public development fixtures. It does not measure a general repository agent with arbitrary file access.

Allow the provider high effort and 4,096 generated tokens including reasoning per request. Keep the local cap of 768. These allowances differ intentionally to give the hosted system room for a useful reply. Both get at most four requests, up to 60 seconds each, and 90 seconds per attempt including tools and grading. Round a remaining request budget down to whole seconds. A refusal, incomplete, invalid, empty or late response ends the attempt as a paid failure. A well-formed response containing invalid code still gets ordinary compiler feedback within the budget. Stop on the first public pass. Only external acceptance counts. Solver time is included in stage time. Provider request time includes starting a local process for that request. The final session write, initial claim, setup, independent transfer checks and accounting audits outside the interaction are excluded.

Preserve all failures in the denominator. Report observed hosted request charges from the frozen rates per accepted task, medians, p95, failure time charged to the deadline, token categories and a success curve. Quote invoice and local energy costs separately when available. Cluster both changes and all three repetitions within each project. Use 10,000 paired project bootstrap draws with seed 450543, plus a stratified check within the five families. Development token ratios use different tokenizers. Without actual local costs and independent unseen tasks this comparison cannot establish economic parity, a replicated advantage or a language contribution.

## Before capture

The [planner](../eval/frontier/schedule.py) pins the input, controller, price, sampling and allocation identities. The [campaign runner](../eval/frontier/campaign.py) supports planning, separate capture and resumption, accounting, scoring, reporting and paired comparison. Use the checkout that first contains this protocol. In that checkout the 044 source, order, assistance and admission digests must match [the frozen revision](https://github.com/Bauda/Axiom/commit/5b768a90119ec1e46622ef6881ac14ff665974f5).

```sh
python -m eval.frontier.campaign plan
python -m eval.frontier.campaign plan --matrix controls --model claude-fable-5-2
python -m unittest discover -s tests -p test_campaign.py -v
python -m unittest discover -s tests -p test_frontier.py -v
```

| Scope | Attempts | Maximum calls | Scenario calls | Scenario cost |
| --- | ---: | ---: | ---: | ---: |
| Python | 120 | 480 | 240 | $13.824 |
| All four conditions | 480 | 1,920 | 960 | $55.296 |

This scenario assumes two standard requests of 1,200 uncached input and 1,200 generated tokens per attempt. It implies one or four serial hours at 15 seconds a call, before tool costs. At 256 KiB per attempt, storage would be 30 or 120 MiB. All are planning assumptions. A conservative hold per call is $37.12576 or $16.16384 depending on provider. These are maximum reservations against a cap. They cover a much larger prompt than expected. They are released after a consistent usage receipt is durable, less the estimated charge. A ceiling below a necessary reservation stops scheduling even if the scenario price is lower. The default ceiling is **zero**.

## Offline evidence and open gates

On Windows and Linux under WSL2, process tests used offline child functions with no network transport. They checked a deadline during a stalled call, a lost response preventing new spend, a completed ledger replay, altered receipts and public prompt matching. Separate live Linux tool checks exercised all four arms with the old feature body. Each gave the expected public failure. These were checker tests without inference. Synthetic schedules cannot be restored by the empirical reporter.

No provider request was authorized or issued. Actual API compatibility, access, retention, served revision, latency, invoices and task success are unmeasured. Use [the operator procedure](../eval/frontier/README.md#optional-public-development-run) only after authorization. Never send private evaluation material through this command.
