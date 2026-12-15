# 016 · Does a verified application behave correctly over a history?

**15 December 2026 · Development gate.** [Frozen source](https://github.com/Bauda/Axiom/tree/d861fce660183686a40a979829cc325ce6e73351) · [Programs and protocols](../examples/flows/README.md) · [Independent models](../bench/applications.py) · [Checker](../bench/verify_apps.py)

A transition that accepts the right record now can leave a wrong value for the next command. Use the same ordered history in three executions and compare every reply with a fourth, application-specific model. The alert oracle indexes a dictionary by account, generation and topic. Axiom keeps only one slot per account and topic and invalidates earlier generations logically. The key-value oracle physically removes expired values. Axiom masks them on read and keeps the revision for later checks. The totals oracle uses unbounded arithmetic to decide whether to commit.

## Gate

Each history contains fixed witnesses, 20,000 seeded additional events, malformed input, a schema mismatch and a missing final LF. Seed 61043. The reference machine sees 37-byte chunks. Separate native processes consume byte streams. Each build starts at zero.

| Application | Input records | Owned state bytes | Windows O3 executable bytes | Linux O3 executable bytes | First wrong reply from verified mutant |
| --- | ---: | ---: | ---: | ---: | ---: |
| Running totals | 20,015 | 65,536 | 117,248 | 16,520 | 3 |
| Versioned map | 20,024 | 131,072 | 117,760 | 16,520 | 7 |
| Alert outbox | 20,037 | 658,432 | 118,272 | 16,520 | 11 |

All 60,076 replies per execution agreed on Windows and Linux in the reference machine and at native O0 and O3. That is **360,456 checks, zero disagreements**. Exact input and output digests and state sizes matched across hosts. Executable sizes depend on the platform and runtime. Fixed storage is separate from process RSS. On Linux, re-running the instrumented C frame boundary added 75,148 replies at each optimization level for each of the two new programs. No sanitizer errors or output differences.

Three wrong changes still satisfied the supplied partial contracts. The totals variant incorrectly rejected an exact maximum. The map allowed a compare-and-swap despite a revision mismatch for some nonzero values. The outbox allowed a claim before the scheduled retry. External histories rejected all three. No model was graded on these public fixtures. The measured result concerns the tested paths, with no population confidence interval.

## A solver limit exposed by a real rule

Checking `((mask >> province) & 1) == 1` inside the complete planner took the original verifier past its 10,000 ms budget on the 36th query. The unsolved question was whether the enqueue rule has a feasible input. That verifier expanded the shift to an integer division tree under a conversion to bits. Keep the same count guard and stay in the bit-vector domain for a right shift feeding AND, OR or XOR. For each legal count the [unit test](../tests/test_bits.py) proves equivalence to unsigned division by its power of two using a symbolic word.

The same planner verified in one observed 884 ms run with 76 solver calls under the same budget. These were development observations during concurrent inference. They establish that the previously blocked program could be checked. They cannot establish a controlled speed ratio.

## Repeat

Use the linked revision with [build prerequisites](../README.md). Run the sanitizer step on Linux. For the old encoding, run the exact same `alerts.axf` file through `python -m axiom flow verify` in a separate checkout of [1adb9c8](https://github.com/Bauda/Axiom/tree/1adb9c81eccb6f494b2ab23db96a1ee240035ca5) with the same dependencies.

```sh
python -m bench.verify_apps --random 20000 --seed 61043
python -m unittest discover -s tests -p test_applications.py -v
axc flow verify examples/flows/alerts.axf
python3 -m bench.flow_sanitize
```

The next question is whether an owner can recover a prefix after an interrupted write while keeping file access outside the guest program.
