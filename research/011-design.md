# 011 · Can a live command menu rescue a cold repair?

**15 December 2026 · Development protocol.** [New cases](../eval/guided.py) · [Control cases](../eval/onboarding.py) · [Shared runner](../eval/cold.py) · [Installer boundary](../eval/installed.py)

In [009](009-results.md) a model supplied the wrong request key 96 times and missed the patch mode 33 times. Test one alternative. An installed transaction advertises just the available commands, recomputed at each step. The client keeps track of the current handle. The model still requests inspection, diagnosis, replacement code, fresh verification and publication. A successful edit must pass all five steps and independent checks.

## Fixed comparisons

Use the eight new public cases as the primary set. Separately report the eight cases already seen in 009. Each set has four upgrades. Each task gets four fresh sessions, one per interface. Rotate arm order. No examples from the test set. No source tree or evaluator access. All arms use the same installed version and per-cell budgets.

| Arm | Supplied information and allowed responses |
| --- | --- |
| packet | Same procedure as 009 with the current hello, bootstrap card, every session and edit record, raw handles and a JSON request per turn. The current guide operation is also available. |
| guide | Live guide display and one plain command per turn. Unrestricted decoding. No client repair of generated code. |
| grammar | Same screens as guide. Constrain the command with the exact GBNF sent by the tool on the previous step. Write payloads can still contain invalid code. |
| goal | Same as guide with the original request repeated verbatim at the end of each nonterminal menu after the first command. Unrestricted decoding. |

We predict that guide completes more repairs than packet on the new set. Grammar and goal are secondary comparisons against guide. If the guide cannot get at least four of eight new tasks through the entire process, try removing more mechanical actions from the model. Track failures within each phase. Consider context savings only when success holds up. Descriptive paired counts, no generalization from this small self-authored sample. No conventional or frontier control.

The goal arm was added before scored generation after an unscored upgraded calibration on the same separate clamp exercise as 009. Guide and grammar found the overflow and repeatedly tried to preserve the bad arithmetic. Repeating the requirement changed the attempted repair but also exhausted the turn limit. No second chance on scored cells.

## Conditions and acceptance

Use the [009 installation and resource protocol](009-design.md), [pinned Qwen and runtime](008-design.md), one sequence, greedy, no thinking, no prompt cache. Supply installed changes since dev1 for every upgraded case. A separate process audits and revalidates the old database before interaction. Only one binding has write authority. At most 12 calls with 192 completion tokens each and a 90-second interaction limit. A late reply is charged and discarded. Commit ends the attempt. Guided abort is terminal. A failed infrastructure cell prevents a complete report.

Meter all input and output tokens including retries and repeated context. Count the initial materials and additional documentation responses separately as a diagnostic. For guided commands count the entire screen, including observations and any repeated goal, toward this diagnostic. These counts overlap with tool tokens and the metered input. A terminal receipt is recorded even when no further request consumes it. Record grammar bytes outside the token total. Include all preprocessing in interaction time. Report setup, fresh reopen and grading separately. No paid calls.

A valid workflow requires an actual target inspection, observed seeded diagnostic, changed and verified final draft and a durable commit. Reopen, audit and check the read-only binding in a fresh process. Compile each committed definition with the frozen native compiler and run it inside the Linux judge on its full finite domain. Compare output to a separately written Python expression. Charge wrong commits, deadline, malformed and incomplete actions as failures. Count exactly one patch request in a first-patch pass. Keep every failure.

## Reproduce

Use the revision introducing this design for the runner on both hosts. Install [dev4](https://github.com/Bauda/Axiom/tree/0f7bb0583c7073c40d97a73610159bd98e1a8ff5) as CURRENT and [dev1](https://github.com/Bauda/Axiom/tree/af55faa2537e9dec6b438f46181c1a49db934b46) as OLD in two clean environments with verify and native extras. Pass their Python executables. Use a fresh private destination. The report and compare commands reproduce the two strata.

```sh
python -m eval.guided plan
python -m eval.guided admit
python -m eval.guided run SERVER MODEL CURRENT OLD ../guide
python3 -m eval.guided score ../guide
python3 -m eval.guided report ../guide ../guide.csv
python -m eval.guided compare ../guide.csv
```

Seed 11039. Order digest `b8fd928e0221f86d15c73125805796718836326c3a10916b68fa80b9de64c927`. Installed reference `a98318ae2b0ef2d8c4f1b1b8f4e077ab115be1b2322b7f81aa93b0b2b5bea810`. Resume takes the same arguments as run and refuses to retry a claimed attempt.
