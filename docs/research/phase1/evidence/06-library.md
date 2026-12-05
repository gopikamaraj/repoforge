# Stage 6: library entries

| item | decision | evidence |
|---|---|---|
| filesystem predicates | **not added** (stopping rule: 0 dev commits; f40631ba is behaviour-preserving) | P1-D9 |
| `required` predicate + conditional error fields + `envvar` field | added (named single-commit exception, P1-D11; catalogue row 14) | 1b0e19f5 **encodable**: 46 spec tests, 26 fail at P, 1 upstream f2p, 1 try, 0 regressions |

Stretch items were not attempted. Each is an IR gap for one or two dev commits (the class comes from the commit's own diff):

| commit | stretch item | gap |
|---|---|---|
| a6e0d293 | prompt (`show_default=False` hides the default in the prompt) | IR gap: prompts are not modelled |
| 546f2851 | lazy defaults (callable `flag_value` must not be called) | IR gap: callable values |
| 70c673d3 | eager order of the generated help option | IR gap: processing order plus the implicit help option |
| f82ee1ff | `get_default` without a type cast | IR gap: introspection API (`get_default`) is outside the invocation model |
| d2e4a42f | type guessed from the default (`_guess_type`) | IR gap: type inference from defaults |

Each of these would need a new op that unblocks one commit; only the help-option cluster (047adef2, 0b7a9acc, 70c673d3) reaches the stopping rule's threshold of 2. It is the best Phase 2 candidate.
