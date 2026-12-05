## The factory from a repo

*Draft for later integration; research branch only. Nothing here is counted.*

RepoForge's rule is **models propose, code decides**. This applies it to the first step too: deciding what to build.

1. **Repo model** (code): surfaces from the syntax tree, the behaviour already built, the capability map with peer
   evidence, the coverage grid and the operation catalogue.
2. **Proposal** (model, from lists): which gap, which surface, which rules, which slot values. Code assembles the
   specification; the model never writes one.
3. **Verification** (code): interpreter, grounding, novelty against the pin, duplicate gate, Lean.
4. **Portfolio** (code): which verified intents to build, for variation.
5. **Code** (bindings first, model only where no binding fits; tests decide).
6. **Build and validation**: two byte-identical builds and Harbor's oracle, nop and wrong solutions.

```
repoforge factory run --repo click --ideas 30 --run-id <id>   # needs the local model and Docker
repoforge factory run --replay <id>                            # no model: same bytes
```

On click, 30 ideas led to 5 Harbor-accepted research packages; the no-model enumerator and free-form specifications
led to none. They are single-rule new parameter types whose names often do not match what they do; none is counted.
Results and limits: `docs/research/intent/INTENT_RESULTS.md`.
