# 015 · Testing the native record boundary

**15 December 2026 · Correctness gate.** [Compiler revision](https://github.com/Bauda/Axiom/tree/3ba7716352a169b251cfca9887316b50bfeb1959) · [Wire format](../spec/flows.md) · [Generator](../bench/utf8.py) · [Driver test](../bench/flow_sanitize.py)

Stateful edits can corrupt later records if an invalid tail, partial write or stale row slips through. Move framing, byte decoding and the order of stores into the compiler and driver, and keep an independent executable model. Reject this implementation on any disagreement or sanitizer diagnostic.

## Decoder

The [probe](../bench/probe.c) sends length-delimited frame contents directly to the generated decoder. This includes LF and NUL, which a text shell or ordinary line splitter could transform. The oracle uses strict Python UTF-8 decoding, separately rejects four forbidden characters and computes the 32-bit hash independently. Check every returned status and all four words, even on failure. The [program](../examples/flows/utf8.axf) emits byte count, Unicode scalar count, hash and tag.

The same 1,199,873 records cover the empty string, all 256 individual bytes, 65,536 ordered byte pairs, every Unicode scalar value encoded as UTF-8, directed second-byte and continuation boundaries and 2,048 seeded random strings. Some strings occur more than once. Python accepted 1,130,522 records.

| Target | O0 comparisons | O3 comparisons | Mismatches |
| --- | ---: | ---: | ---: |
| x86-64 Windows, MSVC 14.52 | 1,199,873 | 1,199,873 | 0 |
| x86-64 Linux, GCC 13.3 under WSL2 | 1,199,873 | 1,199,873 | 0 |

Both use LLVM 20.1.8 through llvmlite 0.46.0. On both hosts the fixture SHA-256 was `f9aa882c5fd02fa100952daa707b38840cbad6695914f1c1f05b9393dd4c6204`. The output digest was `4e39a4d1fc3c570bbb987bfaf519f1251732da399299e08fa6c6ecbe827d4682`. These comparisons exercise each valid scalar individually. They cannot cover every possible sequence of multiple scalars.

## Framing and state

Instrument the C driver with GCC AddressSanitizer and UndefinedBehaviorSanitizer. Feed the two programs oversized records, boundary lengths, runs of empty frames, modified valid records, random bytes and an unfinished suffix. Compare complete output against the Python machine for each optimization level.

| Program | Input bytes per build | Replies per build | Levels | Differences or sanitizer reports |
| --- | ---: | ---: | --- | ---: |
| Running totals | 767,523 | 75,148 | O0, O3 | 0 |
| Text inspection | 755,175 | 75,170 | O0, O3 | 0 |

The instrumentation covers C code only. Trusted assumptions include correct code generation, linking and state ownership. This finite, deterministic result has no statistical interval. No throughput or model success is inferred. The next test is a sequence of state changes with a separate application oracle and crash recovery.

## Repeat

Use the linked revision with the [native prerequisites](../README.md). Run the sanitizer command under Linux with GCC and its sanitizer libraries. Later versions include additional programs in that command.

```sh
python -m unittest discover -s tests -p "test_flow*.py" -v
python -m bench.utf8 --full
python3 -m bench.flow_sanitize
```
