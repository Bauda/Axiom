# 030 · A native Marv control for the same changes

**16 December 2026 · Infrastructure check.** [Protocol and setup](../eval/marv/README.md) · [Native results](030-marv.csv) · [Original tables](020-admission.csv)

A conventional-language comparison leaves open whether another language designed for agents could already solve the same problem. Before asking a model to edit Marv, require that a known correct edit works through the exact adapter and the same independent judge. Reject the adapter if any expected state or response differs.

We compiled the ten [020](020-design.md) starting functions and all 40 reference replacements with Marv v0.10.1 on Linux. For each task the adapter changed only the named expression in the original function, then checked that the entire resulting source matched the target rendered independently from its tree. Each executable processed all legal pairs of one event and one initial state.

| Functions | Transitions | Different replies or states |
| --- | ---: | ---: |
| 10 starting programs | 20,504 | 0 |
| 40 single changes | 82,016 | 0 |

All 50 observed output digests matched their original independent oracle digests. Build and link summed to 18.629 s, with median 0.374 s per program. Invocations including the external isolation boundary summed to 0.836 s, median 0.017 s. These are development costs during concurrent work. Separate live tests accepted a correct deposit exception, rejected a plausible overbroad exception for regressions and recorded a malformed edit as a compile error.

The first adapter tried an expression form of a conditional that the pinned compiler rejected. The corrected framing uses arithmetic selection only for total, bounded leaf values in trusted source. All 50 programs were regenerated and rechecked. This gate establishes executable coverage for the supported subset. **No model answers were used or scored.** Future trials must furnish the same public observations, scope and attempts to every language.
