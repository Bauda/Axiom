# 006 · Familiar function replay

**15 December 2026 · Retrospective development diagnostic.** [Replay script](../eval/function_replay.py) · [Initial outcomes](006-initial.csv) · [Corrected Python control](003-wrapper-replay.csv)

Most Python answers from [003](003-results.md) included a function declaration. We added an editor accepting function declarations, local assignments, branching and returns. Its mathematical relation is checked by the solver before native compilation. We submitted the same 40 Python answers without regeneration to the new editor. No raw answers are distributed.

The [first version](https://github.com/Bauda/Axiom/tree/60735a57dbee6ecfabe60aa86751e8a5e306de8b) passed 14 cases. Twenty compiled but failed the independent oracle, three were rejected as syntax, two could not prove the intent and one was rejected as a type error. All 14 passes also passed the corrected Python control. The three missing Python passes exposed gaps in local arithmetic updates, byte packing and checking large products against small thresholds. The compiler also rejected a function whose decimal accumulation could exceed u32 and an implicit conversion from a boolean to a number.

Use `python3 -m eval.function_replay TRIAL NEW.csv` with a locally generated [003 trial](003-design.md) and the Linux judge environment. The diagnostic only changes the consumer of the Python answers. It cannot establish an improvement on new tasks. Exact outputs can differ between local inference builds.

## Targeted follow-up

Added local arithmetic updates, checked unsigned bit operations and a proof-guided alternative for comparing products with literal bounds. This recovered the three missing passes, including a full-width product whose mathematical result can exceed signed 64 bits. The [second replay](006-expanded.csv) passed the same 17 tasks as the corrected Python control. Twenty answers compiled and failed the behavior checks. One each failed translation, syntax and typing. These gains were developed with knowledge of the failures.

A development check for variable left shifts exposed expensive integer and bit-vector conversions. Finite dispatch to constant scales proved `if lt y 32 shl 1 y 0` in 15.7–21.9 ms across ten warm-process queries on Windows. The earlier encoding took 1,877 ms in one observation. Keeping nested bitwise operations in one bit-vector expression also eliminated a three-second timeout on an XOR identity. These observations motivated the implementation choice. They are outside the paired performance study.

Run `python -m unittest discover -s tests -p test_bits.py -v`. The interpreter and native code at levels 0 and 3 matched an independent mixed operation on all 65,536 pairs of byte inputs on Linux and Windows. The tests include narrowing, shift counts at the word width, loss of a high bit, wide comparisons and exact changes to local variables.
