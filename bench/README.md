# Native development gates

Use the full installation in the root README on Linux x86-64, a C toolchain with GNU binutils and [rustc](https://doc.rust-lang.org/rustc/codegen-options/index.html) 1.90.0. Z3 and LLVM are the pinned Python wheels. Stop inference and run on an otherwise idle machine. Use one available logical CPU, replacing 4 if necessary. Output directories must be new.

```sh
python3 -m bench.differential --programs 192 --seed 734005 --inputs 512
python3 -m bench.run ../guarded --policy guarded --samples 40 --core 4
python3 -m bench.run ../optimized --policy simplify --samples 40 --core 4
python3 -m bench.report ../optimized/samples.csv
```

The runner validates each result before timing and uses the same opaque C caller in separate processes. Each emits kernel time, process peak resident memory and checksum. The parent records process time including startup. Reports give Axiom divided by Rust. Each tuple contains geometric mean, paired bootstrap 95% lower and upper bounds, median and p95. See the [experiment](../research/004-scalar.md) for design and limitations.

The generated-program gate compares independent interpreter results with unoptimized guarded, optimized guarded and proof-guided objects linked into a separate test binary. It includes valid inputs, range errors, false preconditions, short-circuiting, casts, signed values, division and nonlinear operations. It records solver unknowns and attempts to shrink an observed discrepancy. It is not a general compiler proof.
