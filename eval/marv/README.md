# Marv control

Use one pure function over a fixed event and one state row. The edit replaces one Boolean expression. The complete transition, including the reply and **all** new fields, goes to the same external judge used for the conventional policy controls.

The [upstream release](https://github.com/joaoh82/marv-lang/releases/tag/v0.10.1) is Marv v0.10.1 for x86-64 Linux. See the [project and license choices](https://github.com/joaoh82/marv-lang/tree/v0.10.1), [code generation notes](https://github.com/joaoh82/marv-lang/blob/v0.10.1/docs/run-and-codegen.md) and [implementation of the CLI](https://github.com/joaoh82/marv-lang/blob/v0.10.1/crates/marv-cli/src/main.rs). No Marv source or binaries are included. Keep tools and local output outside the checkout.

Use the [Linux judge prerequisites](../README.md) with GCC and binutils, plus GitHub CLI to retrieve the release. Set `BWRAP` to an absolute path if bubblewrap is outside PATH. Start in the repository root with the Python environment activated.

```sh
set -eu
dest=$(mktemp -d)
base=marv-v0.10.1-x86_64-unknown-linux-gnu
gh release download v0.10.1 --repo joaoh82/marv-lang -D "$dest" -p "$base.tar.gz*"
(
    cd "$dest"
    echo "70c0263e422c457f930f24c1c77cd319fe932ea03a6d4bab1982ef5b09b753ce  $base.tar.gz" | sha256sum -c -
    sha256sum -c "$base.tar.gz.sha256"
    tar -xzf "$base.tar.gz"
)
export MARV="$dest/$base/marv"
python3 -m unittest eval.marv.test_linux -v
python3 -m eval.marv.check "$dest/gate.csv" --collect
```

[The build adapter](build.py) checks the executable size and SHA-256 on every build. The compiler emits an object with a content-addressed global symbol. The adapter verifies its name and links a [fixed C caller](driver.c) inside a separate build namespace. It uses no shell interpolation for candidate expressions. The only writable host bind inside a build is a fresh output directory. Successful candidates run with the external judge's separate runtime restrictions. There is no host execution fallback.

## Deliberate limits

* Bounded unsigned integers map to nonnegative `i64`. Boolean fields use the compiler's word representation. The fixed-size return array uses a length followed by signed words. An arena of 1,024 words resets on each call. Check the returned address, size and length before printing a reply.
* Trusted application code fixes the signature, first-match order, writes and code for each decision. Candidate text passes a size, character, identifier and nesting filter. Marv remains responsible for parsing and type checking. Execution failures and wrong results count against the submitted candidate.
* For the original programs, a minimum, maximum or conditional selecting two integer leaves uses a Boolean-to-integer cast and weighted sum. These operands are total and bounded. Unsupported forms fail during task preparation. Candidate edits use ordinary Marv syntax directly.
* This adapter tests **replacement of one condition**. It does not evaluate Marv's general tooling, editor, packages or whole-program performance. Every additional corpus needs its own native equivalence checks before inference.

[Study 030](../../research/030-marv.md) records the first equivalence gate. Audit the published rows on any supported Python host with `python -m eval.marv.check research/030-marv.csv`.

## Model comparison

[Study 062](../../research/062-design.md) uses five direct prompts and two decisions per response. Pin the source revision given in the study record before generating. Set up Python with the native and verify extras, the [isolated Linux runner](../README.md), Rust and the pinned Marv release above. Check the [admission table](../../research/062-admission.csv) from the repository root.

```sh
python3 -m eval.marv.admit research/062-admission.csv
python3 -m eval.marv.admit "$fresh_table" --collect
python3 -m unittest eval.marv.test_linux -v
```

The second command checks original programs and intended edits in all five presentations. It uses a new output file. Compare the observed hashes and case counts. The candidate hashes describe build products that can depend on local tools. Keep the published table unchanged in the frozen checkout.

On Windows, use a fresh directory outside Git and the local [Qwen and llama.cpp setup](../../research/003-design.md). The study uses the reasoning settings in [sampling.py](../sampling.py). The manifest pins the order, worker libraries, model digest, compiler and source. Replace `run` with `resume` after an interrupted session. An outstanding claim cannot be retried.

```powershell
python -m eval.trial --study language plan
python -m eval.trial --study language run $server $model $trial
```

On Linux point `$trial` at that same private directory. Use new file names for `$attempts` and `$first`. The no-model generator and the public decision process each run before the oracle loads. Each choice gets a receipt. A separate seal covers all 600 decisions and the judge environment. The two Axiom presentations compile to the same original program. Translation of a fallback still has to execute correctly in each target.

```sh
python3 -m eval.marv.baseline "$trial"
python3 -m eval.marv.choose "$trial"
python3 -m eval.trial --study language score "$trial"
python3 -m eval.marv.baseline "$trial" --compare "$first"
python3 -m eval.trial --study language report "$trial" "$attempts"
python3 -m eval.marv.report "$attempts" "$first"
python3 -m eval.session_report "$attempts" --private "$trial"
```

For public replication without the worker use `python -m eval.trial --study language compare "$attempts"` and the two-table report above. The primary interval is under `by_application`, `infix-recovery/marv-recovery`, `all_apps`. The generic top-level paired table resamples tasks and is secondary. Both decisions pay full token cost. Use the session report to count calls only once. The helper is an Axiom service in **every** assisted presentation. This is a matched tool control for a bounded change, with no claims about the upstream language beyond that experiment.
