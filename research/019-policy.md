# 019 · Locate the first changed decision, even when the reply is unchanged

**15 December 2026 · Development calibration** · [Revision d7073b9](https://github.com/Bauda/Axiom/tree/d7073b9cc7ef8f24e3c9c6f8d7356e0f7bcce0ae) · [Raw measurements](019-calibration.csv) · [Ten requests and evaluator](../bench/policy_lab.py) · [Agent procedure](../spec/policy.md)

[014](014-results.md) found that offering a new operation did not induce direct use. Try moving edit generation out of the model. Given a failing trace, can a compiler derive a useful set of candidate changes to an existing decision? The experiment here measures what a selector could achieve on known development cases. **No model selections are counted.**

## Mechanism

Consider two executions from the same initial rows with one modified guard. Until the first different reply or stored row, they have identical entry states. At the first difference the new guard must flip a decision the original machine reached. Forcing that choice at that single event must produce the requested reply. A row may change even if the reply is unchanged. Check every prefix step through the first failing observation, and require a possible first divergence in each failing history.

On a two-command test, the earlier update silently discards a value whose absence only becomes visible on the next read. An immediate-output filter at the failing read would miss the earlier guard. The [small regression](../tests/test_policy.py) enumerates 81 two-step histories and 18 single-guard changes. All 651 pairs that changed an observed output retained the candidate after filtering. This finite check complements the argument above.

Two searches share this filter. The plain search changes a comparison, field, literal, polarity or logical operator, drops a term or adds a condition. The second search also favors fields and constants mentioned in the request. It detects command tags from equality tests against multiple constants and can restrict an edit to a tag seen at a possible divergence. This reduces interference between commands that share a rule. The study changes ranking and search space together.

Both use the [same reference machine](../axiom/flow_runtime.py), [guard checks](../axiom/guard_region.py) and equivalence testing on abstract rows. Up to six distinct options survive per task. The [illustrations](../axiom/distinguish.py) vary a field after a concrete prefix to separate the options. They show only enough outputs or stored fields to distinguish the groups. No desired value is supplied for these variations. Related approaches include [distinguishing input synthesis](https://people.eecs.berkeley.edu/~sseshia/pubdir/icse10-TR.pdf), [Learn2Fix](https://mboehme.github.io/paper/TSE24.pdf) and [multiple-choice query synthesis](https://doi.org/10.1145/3808279).

## Calibration

The author wrote five map changes and five outbox changes, with a failing history and separate target guard for each. The search saw the unchanged program, request and public history. After proposals, the evaluator required fresh full verification and compared complete transition behavior to the target, either by identical checked structure or by a solver proof. Alternatives required a replayed difference. All ten targets disagreed with the old program on a supplied example.

| Requested change | Plain position | With command specialization | Options in second search |
| --- | ---: | ---: | ---: |
| Deadline equality | 2 | 1 | 6 |
| Revision wildcard | absent | 1 | 6 |
| Retry of expired value | 1 | 1 | 6 |
| Conditional creation | absent | 3 | 6 |
| Reject plain overwrite | absent | 4 | 6 |
| Strict claim readiness | 1 | 1 | 3 |
| Three attempts | 1 | 1 | 6 |
| Require empty acknowledgment deadline | 1 | 1 | 3 |
| Duplicates in selected provinces | 1 | 1 | 1 |
| Permit immediate retry | absent | 2 | 3 |

Taking the first option yielded 5/10 in the first search and 7/10 in the second. Perfect selection could reach 6/10 and 10/10 respectively. The second search was developed after reviewing the first failures. The counts are calibration results and supply no out-of-sample interval. Of 99 pairs in the second menus, **37 still lacked a distinguishing concrete illustration**. Four searches stopped at 24 checked candidates. Even exact symbolic differences can involve unreachable rows.

## Cost of screening a guard

Once the original source is fully verified, the compiler represents one guard by a symbolic switch. It collects the verifier's obligations for the rest of the machine once. Each replacement must be safe at every reached entry. The compiler tests downstream safety when the new decision differs and checks every affected rule for feasibility. It can reuse concrete failed rows to reject other candidates. A screened option is advisory. [Picking it](../axiom/policy_menu.py) rechecks the full program, examples and the reconstructed menu before any save.

| System | Ten searches with screening | Ten with ordinary full checks | Ratio of totals | Screened median | Full median |
| --- | ---: | ---: | ---: | ---: | ---: |
| Windows x86-64 | 16.920 s | 100.424 s | 5.94× | 1.289 s | 5.432 s |
| Ubuntu 24.04 on WSL2 | 14.896 s | 74.647 s | 5.01× | 1.227 s | 4.575 s |

Fresh runs in a clean checkout gave identical ordered candidate identities across both environments and both verification methods. The second search considered 154 example-consistent changes at the verification stage. It used 550 initial and 524 additional solver queries versus 8,496 with fresh full checks throughout. Totals include generating the concrete illustrations and exclude judging against the target, rechecking an owner's selection and model inference. This single paired sweep used screening first, with no attempt to estimate a timing interval. Desktop and development activity continued.

## Reproduction

Use the revision above with the verifier installed. Both commands print one JSON record per request. The ordered list digest in the CSV is `axiom.core.digest("lab-order", row["ids"])`. The first run uses a 30-second search budget, as does each screened pass of the second run. The ordinary verifier control allows 120 seconds for the same search. The CLI uses a shorter default.

```sh
python -m unittest discover -s tests -p test_policy.py -v
python -m bench.policy_lab --full --plain
python -m bench.policy_lab --full --ablate
```

The next comparison should use fresh applications, include the first-option baseline, equalize access to public examples and test whether a small model benefits from seeing concrete contrasts. A system that supplies the same options to a conventional language could produce the same gain. Measure that control directly.
