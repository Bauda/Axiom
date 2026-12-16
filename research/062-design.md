# 062 · Does editing a checked guard help when other languages get the same recovery?

**16 December 2026 · Development protocol** · [Policy cases](020-public.json) · [Earlier local trial](020-results.md) · [Marv admission](030-marv.md) · [Relative search](039-results.md) · [Run instructions](../eval/marv/README.md#model-comparison) · [Admissions](062-admission.csv)

The [Marv adapter](../eval/marv/README.md) already ran 102,520 independently specified transitions. That establishes equivalent starting programs on these cases. It tells us nothing about how a model fares when asked to change them. This study also tests a practical use of the compiler. If an edit fails the public example, replace it once with the first verified alternative. Can the model add anything to deterministic search?

## Design

Use the 40 existing development requests from 020, ten applications and four changes per application. The same Qwen3 4B Q4_K_M release makes one direct edit per arm and seed. Give every arm the original policy, public types and bounds, example history, requirement and a short syntax reminder. Supply no menu or location hint. An answer must name a single existing nonterminal rule and supply its new Boolean condition. Use five presentations.

1. Python with the original Python function.
2. Rust with the original Rust function.
3. Marv v0.10.1 with the admitted pure Marv function. Its result has a fixed array layout and Boolean fields cross the boundary as words.
4. Axiom with familiar infix guards.
5. The same Axiom program with prefix guards. Verify that both Axiom presentations parse to the original identity. Vary only the condition notation and its instructions between those two arms.

Use seeds 620101, 620107 and 620111. Shuffle tasks separately per seed and rotate arms. Freeze prompts, scheduling and grader before generation. Use the existing [reasoning profile](../eval/sampling.py), 512 reasoning allowance, 768 total output tokens, 60 seconds per request and 90 seconds through final evaluation per view. No cache reuse, no paid calls, no replacement of failed answers. Separate generation from grading. Keep model replies, per-call logs and runtime files private.

## Two predeclared decisions per response

**Direct** submits the edit unchanged. **Recovery** keeps an edit only if it builds and passes the supplied history under its own language. Start each history with zero state. Step through its inputs using the actual candidate state and compare the public replies. Reject malformed state and violations of the stated invariant. In Axiom the normal compile step includes verification. On a malformed, empty, truncated, unbuildable or publicly failing edit, invoke the existing relative guard search once using the public example and requirement. Use its first proposal, translated into the target language, without inspecting its grade. Failure to find or render an edit counts against Recovery. Treat an unavailable judge as an infrastructure failure. The direct answer and recovery decision must both be fixed before consulting any expected transition table.

The same Axiom search assists all four languages. Count the public check and all search work for each Recovery attempt that uses them. Charge the full inference cost to both views. Report the cost of each policy separately. Independently validate the first proposal and its translation on every task and language. This supplies a no-model comparator. Recheck all original programs and intended edits under the frozen toolchain. The external judge compares replies **and** complete next state on every admitted pair of valid input and state. No adjustment of policy choices after seeing grades.

## Prediction and analysis

Primary comparison is **Axiom infix Recovery minus Marv Recovery**. Predict that much of the gain over direct editing transfers, making a language-specific win difficult. Require a strictly positive lower endpoint of the paired 95% interval and at least five points net before calling a development win on this subset. A zero-crossing interval leaves the difference unresolved. It cannot establish equivalence.

Report direct and recovery passes over all 120 attempts per presentation, paired changes, successes and failures by seed, changed and regressed transitions, format and compiler failures, recovery triggers, tokens, elapsed time including failures, board samples where available and costs per pass. Resample ten whole applications 10,000 times using the existing [application comparison](../eval/policies/study.py) with seed 31037. Keep all four related tasks and all three repetitions together. Other comparisons are exploratory. In particular compare both Axiom notations, Recovery against Direct within each language and the final policies with the deterministic first choice.

These are familiar cases used to develop the helper. The task is one condition in a fixed project. Scores measure this edit procedure, including differences in language presentation, normal type checking, adapters and executable behavior. They cannot establish a blind result, an advantage on general programming or the quality of an entire language ecosystem. No hosted model participates.
