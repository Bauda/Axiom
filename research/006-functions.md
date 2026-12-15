# 006 · Familiar function replay

**15 December 2026 · Retrospective development diagnostic.** [Replay script](../eval/function_replay.py) · [Initial outcomes](006-initial.csv) · [Corrected Python control](003-wrapper-replay.csv)

Most Python answers from [003](003-results.md) included a function declaration. We added an editor accepting function declarations, local assignments, branching and returns. Its mathematical relation is checked by the solver before native compilation. We submitted the same 40 Python answers without regeneration to the new editor. No raw answers are distributed.

The first version passed 14 cases. Twenty compiled but failed the independent oracle, three were rejected as syntax, two could not prove the intent and one was rejected as a type error. All 14 passes also passed the corrected Python control. The three missing Python passes exposed gaps in local arithmetic updates, byte packing and checking large products against small thresholds. The compiler also rejected a function whose decimal accumulation could exceed u32 and an implicit conversion from a boolean to a number.

Use `python3 -m eval.function_replay TRIAL NEW.csv` with a locally generated [003 trial](003-design.md) and the Linux judge environment. The diagnostic only changes the consumer of the Python answers. It cannot establish an improvement on new tasks. Exact outputs can differ between local inference builds.
