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
