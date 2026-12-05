# Research Phase 2: results (generalise to unseen commits)

Branch `research/phase2` (from `research/phase1` tip 5e003b2), worktree `../repoforge-research-p2`. No model was called. Every spec, extension and task spec is human-authored by this session. Command dispatch and shell completion are out of scope and left out of every denominator.

## In one paragraph
What generalises is the **semantics**:
- The era model describes click's flag, default, envvar, help and prompt rules across nine release eras, checked black-box against release tags.
- Every in-family commit of the three blind batches was **specified correctly from its message alone**. Five of the six written in-family specs were faithful at the first attempt; the sixth could not run until the harness fix P2-D12. None needed repair, so the spec-authoring error rate is 0.

What does not generalise is the **code side**:
- Every one of those faithful specs then failed to compile, because the change it needs (a parser mechanism, a one-line `if` widening, a six-site rework) has no binding template.
- The rest of each batch is long-tail IR gaps.

**Held-out coverage stayed at 0/6 in B1, B2 and B3** while dev coverage rose from 14/26 to 27 encodable. Extensions work as a mechanism: both provisional extensions made their motivating commit encodable and produced an ACCEPTED task. But **neither recurred in B3 (0/2 confirmed)**. The long tail does recur, in capabilities that were not chosen: `nargs` appears in 5 blind commits.

## The held-out curve
| batch (freeze) | catalogue at the freeze | overall first attempt | overall repaired | in family first / repaired (by message) | written specs faithful (first) | classes |
|---|---|---|---|---|---|---|
| **B1** (d33e726) | 14 ops + era table (7 eras), multi-site bindings, version-aware anchors | **0/6** | **0/6** | 0/3 / 0/3 | 3/3 | binding 3, IR 3 |
| **B2** (7b071c9) | 16 ops (+ `help_option`, `prompt`), 9 eras, + 4 bindings | **0/6** | **0/6** | 0/2 / 0/2 | 1/2 (af24c8de could not run: harness version gap) | binding 1, version 1, IR 4 |
| **B3** (58768b7) | 17 ops (+ `extension`) + 2 provisional extensions, layout-aware harness | **0/6** | **0/6** | 0/1 / 0/1 | 1/1 | binding 1, IR 5 |
| era-stress (d33e726; parents < 8.0; reported, not targeted) | as B1 | **0/8** | **0/8** | 0/1 / 0/1 | 0/1 (could not run) | version 1, IR 7 |

In-family counts use the core catalogue only. No provisional extension was confirmed on B3, so none counts as catalogue there. Evidence: `evidence/03-b1.md`, `06-b2.md`, `08-b3.md`.

## Failure classes per batch
| | IR gap | binding gap | version gap | surviving spec error |
|---|---|---|---|---|
| B1 | 3 (option-string check, eager callback output, nargs) | 3 (985ca165, 94cc293e, d314f45b) | 0 | 0 |
| B2 | 4 (callbacks, float range, parent context, unknown-option errors) | 1 (f1a41de4) | 1 (af24c8de: pre-`src/` layout; P2-D12; then pre-release API) | 0 |
| B3 | 5 (path objects, decorator reuse, nargs, variadic arguments, option-string check) | 1 (32eec714) | 0 | 0 |
| era-stress | 7 | 0 | 1 (81930b58) | 0 |

## Spec-authoring error rate (first attempt vs repaired)
| | B1 | B2 | B3 |
|---|---|---|---|
| specs written | 3 | 2 | 1 |
| first attempt encodable / repaired encodable | 0 / 0 | 0 / 0 | 0 / 0 |
| specs that a black-box repair could improve | 0 (all faithful; binding failures) | 0 (one faithful, one could not run) | 0 (faithful; binding failure) |
| **error rate** | **0** | **0** | **0** |

No repair round was run in any batch: every written spec was either faithful (its failure was below the spec) or could not run at all. The protocol's second lever (separating spec-authoring error from IR gaps) therefore has a clear reading. **On blind commits the error is not in the spec.** The phase measured no spec-authoring error; the gaps are in the IR's reach (IR gaps) and in the bindings.

## The extension protocol (Stage 7; `evidence/07-extensions.md`)
| extension | motivating commit | laws | motivating replay | new task (Harbor) | B3 |
|---|---|---|---|---|---|
| `count_value` (count options' value domain, help range item) | 3d029e03 | pass | **encodable** (was not-yet) | `count-range` **ACCEPTED**, 100% determinism, D7 0.333 / 0.25 | not confirmed (no B3 commit uses it) |
| `callable_default` (callable defaults: value, `pass_ctx`, help rendering) | 28082793 | pass | **encodable** (was not attempted) | `default-context` **ACCEPTED**, 100% determinism, D7 0.0 / 0.0 | not confirmed (no B3 commit uses it) |

**Provisional 2, confirmed 0.** What that says about the long tail:
- **The protocol is cheap and deterministic once accepted.** Each package is about 200 lines plus a binding, with no core change after P2-D13. Its motivating commit becomes encodable and it yields a validated task.
- **It is a poor predictor of what comes next.** Choosing by "does the capability recur in other projects" (the prompt's list) picked capabilities that did not reappear in six fresh commits. The blind batches' own IR gaps do repeat: `nargs`/variadic arguments 5 times, option-string checks 2, callbacks 2, float ranges 2.
- A frequency-based choice over the *opened* batches would have picked `nargs`. That is the direction for Phase 3, not something to claim for Phase 2. The callable-default capability did recur once, in era-stress 1ac1fb35 (2018), but only as an opened commit.

## Regression table (`evidence/10/regression/`, code 28aa806, clean tree, no foreign containers)
| check | Phase 1 freeze | Phase 2 Stage 2 | **Phase 2 final** |
|---|---|---|---|
| calibration (conflicts-with 91 + duration 81) | 172/172 | 172/172 | **172/172** |
| golden synthesis: conflicts-with hand tests | 27/27 | 27/27 | **27/27** (15 tries, determinism 100%) |
| golden synthesis: duration hand tests | 27/29 | 27/29 | **27/29** (same two known differences) |
| Phase 0 mutant tables (killed / generated) | 9/9, 13/14 (+1 eq), 5/5, 9/9, 5/6 (+1 eq), 5/5 | identical | **identical**; 0 no-binding, 0 survivors |
| Phase 1 task mutant tables | env-presence 2 killed, envvar-default 5 killed + 1 survivor, envvar-first 2, option-example 4 (7 no binding) | – | **identical**, except option-example 6 no binding (one fewer) |
| Phase 1 dev replays (17) | 14 encodable | 15 | **15** (part of the 27 below) |
| whole dev set replayed (35 specs) | – | 25 encodable (Stage 5, 34 specs) | **27 encodable**, 5 faithful-only, 3 not-yet; no previously encodable spec regressed |
| research tests | 74 | 139 | **199** (231 with the contract unit tests after P2-D16) |
| full suite | 408 passed, 2 skipped, 1 xfailed | – | **535 passed, 2 skipped, 1 xfailed** (`evidence/10-full-pytest.txt`, at 5d14c5e; the first attempt failed one rule, that core modules name no repository, fixed at the cause: P2-D16, `10-full-pytest-attempt1.txt`) |

## Task table (both D7 measures; `evidence/09-tasks.md`, `09/d7.md`)
| task | verdict | determinism | max function Jaccard (D7) | max changed-line Jaccard (P2-D14) | status |
|---|---|---|---|---|---|
| count-range (Phase 2) | **ACCEPTED** (oracle 1, nop 0, 2 wrong 0, repeat 1; 2434/0) | 100% | 0.333 | 0.25 | counts |
| default-context (Phase 2) | **ACCEPTED** (oracle 1, nop 0, 2 wrong 0, repeat 1; 2434/0) | 100% | 0.0 | 0.0 | counts |
| envvar-default (Phase 1) | ACCEPTED (Phase 1) | 100% | 0.5 | **0.652** (envvar-first) | **excluded** (P2-D15; kept, not deleted) |
| together-with (Phase 0) | ACCEPTED (Phase 0) | 100% | 0.5 | 0.094 | excluded since Phase 0 (D11; not revisited) |
| the other 14 contracts | as before | – | < 0.5 except the pairs above | < 0.5 | count |

The surviving envvar-default mutant is **equivalent as compiled**, shown with the interpreter (`09/survivor.json`). The IR mutant is distinguishable, and the generated tests already contain the separating case. But the compiled patch puts the flipped order in an unreachable block, so its behaviour equals the reference on 1,052 observations.

## Per-stage status
| stage | status | evidence |
|---|---|---|
| 0 set-up, dev set, baseline | done (408/2/1; 14 encodable / 3 faithful-only) | `00-*` |
| 1 pool, scope, batches, protocol | done (27 pool, 20 in scope, 3×6 + 2 reserve; era-stress 8) | `01-pool.md` |
| 2 eras, multi-site, anchors, consistency | done; **7 in-family held-out: 3/7 encodable (target 5 missed)** | `02-generalise.md` |
| 3 B1 blind | done (0/6) | `03-b1.md` |
| 4 help-option model | done (047adef2, 0b7a9acc, 70c673d3 encodable) | `04-help-option.md` |
| 5 in-family work | done (prompts; 985ca165, a6e0d293, 607316f9 encodable) | `05-in-family.md` |
| 6 B2 blind | done (0/6), then P2-D12 | `06-b2.md` |
| 7 extensions | done (2 provisional, 2 tasks ACCEPTED) | `07-extensions.md` |
| 8 B3 blind | done (0/6; 0/2 confirmed) | `08-b3.md` |
| 9 diversity, open items | **partial**: finer D7, envvar-default exclusion and the survivor done; **9.4 blocked** (B-1: no Stage 2–5 capability changes behaviour at the 8.5.1 pin) | `09-tasks.md`, `BLOCKERS.md` |
| 10 results | done | this file |

## Targets
| target | result | met? |
|---|---|---|
| 7 in-family Phase 1 held-out failures: ≥ 5 encodable after Stage 2 | 3/7 (2cc7244b, 06847da9, 8967b81b); 9caedb92 faithful (binding > 3 anchors); 3 spec errors + IR gaps | **missed** |
| in-family repaired coverage on the last batch (B3) ≥ 60% | 0/1 = 0% | **missed** |
| overall repaired coverage on the last batch; did it rise from B1 to B3? | 0/6 on B3; B1 0/6 → B3 0/6: **did not rise** | reported |
| ≥ 1 provisional extension confirmed on B3 | 0/2 | **missed** |
| calibration 172/172 | 172/172 | **met** |
| no Phase 0 or Phase 1 regression | mutant tables identical or better; dev replays no regression; golden unchanged | **met** |
| 2/2 new tasks ACCEPTED (Stage 9.4, Stage 2–5 capabilities) | not built (B-1). The two Phase 2 tasks (Stage 7, extensions) are 2/2 ACCEPTED at 100% determinism under both D7 measures | **missed as specified** (blocked); 2/2 for the Stage 7 tasks |

## Surprises
1. **Blind specs were right; bindings were the wall.** The worry behind the blind protocol was that Phase 1's held-out failures were spec-authoring errors. Across 6 written blind specs, none needed repair and 5 were faithful first time. Phase 1's held-out spec errors happened when the IR could not say what the message meant (eras), not when the message was misread.
2. **8.0 development commits build machinery.** The B batches are dominated by early-8.0 commits (2019–2021) that add parser mechanisms, type conversions and decorator signatures. Phase 1's change bindings modify behaviour at known anchors, so even in-family changes there have no template.
3. **The harness itself was version-bound.** Commits before click's `src/` move crashed the replay harness (P2-D12). af24c8de then showed a commit that predates its own release's API (string parameter sources before the enum).
4. **Choosing extensions by "recurs in other projects" did not predict recurrence in this project.** The batches' own IR gaps repeat (`nargs` 5×).
5. **The finer D7 resolves three of four function-level ties** and confirms one real duplicate, envvar-default vs envvar-first.

## Limitations
- The batches are small (6 each). 0/6 three times is strong evidence of a binding wall, but not a precise rate.
- I authored the specs, the extensions and their PROPOSALs. The blind protocol limits what I could see, but I had read the B3 messages in Stage 1. The extension choice did not use them, and the 0/2 result is the same either way.
- Era baselines are calibrated on probe specs (black-box). Era 7 keeps a known `multiple` + `default_map` gap.
- Extensions are click-specific in their bindings. The core hooks are generic, but only one adapter exists.
- Stage 9.4 was not built (B-1).

## What Phase 3 should do first
1. **Bindings, not ops.** Every in-family blind failure was a binding gap. Measure a binding strategy that is not a fixed template library, for example a search over small AST edits at the anchors the spec's ops name, verified by the same replay. Run it on the opened B1–B3 commits, then on a fresh blind batch.
2. **Add `nargs`** (tuples, variadic arguments) as a core op family. It now clears the stopping rule on opened commits (5).
3. **Pick extensions by frequency over opened batches, not by a prior list.** Keep the extension protocol: it was cheap and stayed deterministic.
4. **Draw a fresh pool past the pin.** The 28 post-pin commits and the 2 reserve commits are the only blind material left.

## Note on the freeze
After B3's verdicts were committed, `src/` changed once (5d14c5e, P2-D16): wording in comments and docstrings, law fixture data, and two `InstructionStyle` fields with generic defaults. No interpreter, deriver, binding or schema behaviour changed. The research tests pass and both Stage 7 instructions re-render byte-identical. The regression table was run at 28aa806, before that change.
