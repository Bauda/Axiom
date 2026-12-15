# Design decisions

## 2026-12-15 · Start with an independent, executable semantic core

Use Python for compiler iteration. Keep the executable path independent of Python by targeting native objects through LLVM. This lets us test contract extraction, solver witnesses and optimized code without first building two backends. Compare the same LLVM version with optimized Rust. Revisit the host language if measured interactive latency demands it.

Use SHA-256 over an explicit canonical tree for early identities. Positional binders make local renames cheap. A content digest never constitutes proof.

## First research question

Can a compiler generate safe code directly from a functional postcondition, defer only genuinely ambiguous decisions and reduce agent turns? Compare against explicit bodies and bounded search on public development fixtures. Abandon the shortcut if it silently picks policy, accepts unsafe intermediates or saves effort only by shifting it into contracts. Charge for the specification in requirements trials.
