# 034 · How far can a few examples take component search?

**16 December 2026 · Development protocol.** [Exact target study](033-results.md) · [Programs](../bench/assembly_cases.py) · [Additional programs](../bench/assembly_partial.py)

The preceding study supplied a complete equation for the requested output. In real changes an agent may have only a few examples and a written requirement. Can the compiler narrow the discussion to specific inputs on which valid implementations disagree?

## Decision

Measure the fraction of tasks where **at least one of the first six distinct proposals is correct**. An ideal agent can only reach this ceiling if it can identify the intended behavior. Compare additional unlabelled probes to an otherwise identical compiler using only labelled examples. Prefer probing when it gains at least ten percentage points on this development set, the paired 95% lower bound exceeds zero, and it loses at most five points in first choice correctness. Also compare to the small, fixed probe set already used in 033. Retain the simplest configuration with comparable coverage, within two points. Always require a separate explicit selection for these weak specifications.

This is a compiler experiment. It does not show how an agent will answer the questions. Related approaches include [interactive disambiguation in programming by example](https://www.microsoft.com/en-us/research/publication/user-interaction-models-disambiguation-programming-example/) and [selection queries for program disambiguation](https://arxiv.org/abs/2604.08792). Here a question gives one concrete, legal call and the exact results predicted by proposed implementations. It concerns a fixed set of verified call trees.

## Materials

Reuse all 20 known calculations from 033. Start fresh drafts for both plain and crowded catalogs. Replace **both** the target and entry postconditions with true before search, retaining all types, input restrictions and API guarantees. Sample four valid inputs without replacement per calculation using Python's Random with integer seed 340417 plus the zero-based case position in original order. Use prefixes of one, two and four labelled examples. Keep these fixed across catalogs and treatments. There are 120 tasks nested in 20 calculations. The compiler sees only these weak drafts and the requested prefix. It receives no description, reference answer on another input, benchmark identifier or intended formula.

## Procedure

Try three strategies on every task. Shuffle the 360 searches with seed 340421.

1. Group terms by their outputs on the supplied examples alone.
2. Add the legal zero, one, type extrema and short single-argument probes from the prior study.
3. Extend the probe set with input and component literal boundaries, combinations and perturbations of known legal inputs. Cap the total of labelled and initial unlabelled inputs at 20.

Keep the five-call bound, equation preference and proof-driven refinements from 033. Use at most 48 proposed proofs, 24 test rows including hypothetical ones and a 6 s search budget. Stop at six distinct real output vectors. Every proposal must pass a whole-module check and replay all labels. A hypothetical row may separate partial programs internally. It can never become a question. Compute a decision tree minimizing total leaf depths for uniform choice among returned proposals. Check it by walking every choice with the interpreter. A desired answer outside a branch should cause abstention. Even a single remaining proposal can be wrong.

Freeze all proposals before grading. Reconstruct each using its printed expression. Compare the interpreter with an isolated optimized native executable for each distinct saved module on every admitted input. Independently compare all returns with the original functional oracle. Any native disagreement, failed proof or misreported prediction blocks adoption. Include empty menus and budget failures in both denominators. Report first-choice correctness, coverage, menu size, question depth and costs including failures. Bootstrap 10,000 paired resamples of the 20 calculations with seed 340427. These intervals describe variation among these reused calculations. Timings are descriptive under shared load.

A successful result justifies a fresh, separate model experiment with natural language requirements, live feedback and conventional controls. If menus regularly omit the intended behavior, investigate the missing programs before investing in model selection.
