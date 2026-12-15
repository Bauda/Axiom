# Bounded scalar synthesis 1

Use `axc solve DRAFT --json` on a definition whose body is exactly `?`. Contracts are fixed inputs. The command only proposes source. The caller must review and explicitly install it.

For an admitted input x let R(x) be the set of results of the declared type for which the new postcondition is defined and true. A failing arithmetic check inside the postcondition excludes that result. The precondition must be defined over the whole input type and admit at least one input. A successful unconditional solve requires that every R(x) contain exactly one answer.

With `--preserve BASE`, give a complete implementation with identical parameter types in order, return type and precondition tree. Names can change. BASE must pass fresh verification against its own contract. If its result belongs to R(x), retain exactly that result. Otherwise require R(x) to have exactly one member and return it. BASE's postcondition still applies to BASE itself. The command never authorizes weakening a published interface.

The engine asks for one admitted input with two distinct legal results where preservation cannot decide. A satisfiable query must replay with both results. An `ambiguous` response reports this input. Other inputs could even be impossible. Refine the requirements under appropriate authority. Never choose between the alternatives arbitrarily.

Proposals come from reuse, equations, guarded clauses and simple isolation of a result term, tight integer bounds and testing whether true satisfies a boolean output relation. The implementation uses up to 32 guarded clauses or four bound alternatives. Translation tries machine widths, widening and signed floor corrections. The generator is outside the proof boundary. Every proposal must parse, round-trip, prove safe, implement the new contract, and, for preservation, pass an additional all-input query ruling out changes to legal prior answers. Combining that proof of existence with absence of ambiguity proves uniqueness under the selected policy. See [verification](scalars.md).

If search fails, `impossible_at` requires one admitted input with no legal output, confirmed by a separate fixed-input query. Only boolean and u8 outputs receive exhaustive interpreter replay. `search_exhausted` means this bounded generator found no implementation. Timeout, solver errors, malformed requests and inconsistent replay all block publication. No search is complete. Default solver budget is 3,000 ms shared across checks, with cooperative time accounting. No model or example oracle is consulted.
