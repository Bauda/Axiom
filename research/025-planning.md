# 025 · How large would a decisive comparison be?

**15 December 2026 · Planning only.** [Calculation](../eval/frontier/plan.py) · [Price sources and scope](../eval/frontier/README.md) · [Local pilot observations](014-attempts.csv)

The relevant outcome is a successful task within budget, graded independently. For a rough power calculation, average three paired outcomes within each task. Treat independent tasks as the units. On [014](014-results.md), the local Axiom and Python arms disagreed on 47/120 paired runs. The 40 task differences averaged −0.175 with sample variance 0.17657. This supplies a dispersion proxy only. We have no measurements from a hosted model, a complete agent workflow or an independent hidden set.

## Quality gates

Use a normal approximation with 80% power, the lower endpoint of a two-sided 95% interval, at least 200 tasks and complete blocks of 20 for family balance. For a true tie and a three-percentage-point noninferiority margin the approximate count is `variance × ((1.96 + 0.842) / 0.03)^2`. For a true eight-point lead, require the lower endpoint above zero and the observed lead at least five points. Take the larger of the two implied counts. These are simultaneous inequalities on the same estimate, assuming fixed variance.

| Variance of the three-run task difference | True tie, exclude a loss over 3 pp | True lead of 8 pp, demonstrate a win |
| ---: | ---: | ---: |
| 0.05 | 440 | 200 |
| 0.10 | 880 | 200 |
| 0.17657 pilot proxy | 1,540 | 220 |
| 0.20 | 1,760 | 260 |
| 0.30 | 2,620 | 380 |
| 0.50 | 4,380 | 620 |

Do not assume 200 tasks are sufficient to establish economical parity. A positive frontier comparison also needs a positive within-local language effect. Related changes in the same repository are clustered. Their effective information can be much smaller than the task count. The calculations omit the additional cost threshold and independent replication. Before examining hidden results, estimate dispersion and cluster effects on a distinct development set with the actual competing agents, simulate the joint quality and cost gates and freeze the larger required sample. An independently curated, inaccessible grader is still missing.

## Cost scenarios

```sh
python -m eval.frontier.plan power
python -m eval.frontier.plan plan
python -m eval.frontier.plan plan --tasks 1540
```

As a sizing example, suppose each attempt uses six requests, each with 4,000 uncached ordinary input tokens and 1,200 generated tokens including reasoning. Each call then costs an estimated $0.08 at either model's dated standard price. This is a declared scenario. Token counts are not transferable across model tokenizers.

| Independent tasks per set | Three attempts per task, one hosted condition and track | Two hosted conditions and two tracks, one provider |
| ---: | ---: | ---: |
| 200 | $288.00 | $1,152.00 |
| 220 | $316.80 | $1,267.20 |
| 1,540 | $2,217.60 | $8,870.40 |

Replicating with the other provider on different tasks would add a second bill. The 200-task full scenario covers two independent sets, four local and two hosted arms per set, two tracks and three repetitions. It has 14,400 attempts and up to 86,400 requests. At 512 KiB retained per attempt it needs about 7.03 GiB before programs and shared fixtures. The 600-second attempt deadline sums to 2,400 serial hours if every attempt runs to that limit. The calculation does not estimate local energy, operator labor or development expenses. The reservation ceiling in the adapter is deliberately more conservative than this workload estimate.

**No hosted spending was authorized or incurred.** Offline tests verify arithmetic and rejection paths. Provider availability, actual tokens, bills, trust in served version IDs and performance remain unmeasured. An API adapter and a sample-size calculation supply no evidence that one system can beat another.
