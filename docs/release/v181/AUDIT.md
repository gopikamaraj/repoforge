# Determinism audit (read-only), Sat 5 Dec 2026

Scope: tag `v1.7.2-submission` (`6d6133d5`, exported with `git archive`) and `repoforge-irloop` at `41d78cbd`.
Method: reading files and stored reports. No build, test, Harbor run, replay or model call was made.

## Fix first
1. **README:80 is wrong.** It says `max-uses`' "spec, tests, reference patch, wrong patches and instruction were all
   produced by code". The spec is a hand-written IR spec from a Claude Code session (`tasks/SUBMISSION_SET.md`).
2. **AI-written text is in 15 of the 18 counted packages' instructions**, including all 8 in the "deterministic" tier.
3. **`transform` rules (strip, lower) are missing from the numbered Rules** of 3 counted and 2 intent packages.
4. **One build dependency looks unpinned** in all 21 images (`flit_core`).
5. **Two provenance labels hide a model choice** (`deterministic` for specgen specs, `search` for intent specs).

## 1. Task Dockerfiles
- **Identical:** all 21 `environment/Dockerfile` are one file (`93e59399…`); all 21 `tests/Dockerfile` are one other
  file (`b65a6420…`). The 7 intent-synthesis packages (5 evaluation, 2 development) use the same two files.
- **Base image:** pinned by digest (`python:3.12-slim@sha256:37fc60d3…`). The uv image is also pinned by digest.
- **apt:** `git`, `ca-certificates`, `less` pinned to exact versions. Their dependencies are not pinned, there is no
  explicit hash, and `apt-get update` uses the live Debian mirrors, not a snapshot. A removed version breaks the build.
- **Python:** `uv sync --frozen` installs from click's `uv.lock` at the pin (81 packages, 732 sha256 entries; read
  from a stored copy of `/app`).
- **Gap:** click is installed from source with `requires = ["flit_core>=3.11,<4"]`, and `flit_core` is not in
  `uv.lock`. uv should fetch it unpinned and unhashed at build time. Inferred from the files; no build log checked.
- **No `pip install`** in any task Dockerfile.
- **Network at build, besides package installs:** pulls of the two images (by digest) and `git fetch` of
  github.com/pallets/click at a full commit SHA, which is then checked.
- Not among the 21: the zod example images also run `npm install -g pnpm@10.34.9` (version only, no hash), and
  `docker/test-runner.Dockerfile` pins `pytest==8.3.3` only.

## 2. RepoForge install
- **No lockfile** (no `uv.lock`, requirements or constraints file for the Python project).
- **Not pinned exactly:** `pydantic>=2.6,<3`, `pydantic-settings>=2.4,<3`, `typer>=0.12`, `pyyaml>=6.0`,
  `libcst>=1.9`, `hypothesis>=6.170`, `python-dotenv>=1.2`, `pytest>=8`; build needs `setuptools>=68`, `wheel`.
- **Harbor** is pinned in the README (`harbor==0.25.0`); its own dependencies are not.
- Versions that once worked are recorded (DISCLOSURE; `docs/release/evidence/clean-machine-run4.txt`) but not
  enforced. `pyproject.toml` is the same on the intent branch.

## 3. Model-written text in instruction.md and tests

### Renderer inputs
| Route | Inputs | Free text from a model or AI session? |
|---|---|---|
| IR renderer (`synth/instruction.py`) | `title`, `summary`, API `signature`/`doc`/`metavar`, ops (rules), error templates, public cases, adapter style | Whatever the spec holds. The renderer itself calls no model |
| LLM-first (`generation/pipeline.py`) | model's `title`, `goal`, `api_sketch`, rule texts | Yes |
| Local flow (`drafting/local_flow/spec.py`) | model's title, behaviour, signatures, summaries, given/when/then, cases | Yes (code only lays it out) |
| Intent (`intent/menu.py` then IR renderer) | title, summary and docs built by code from chosen rule ids; templates from code lists | No. Model **choices** only |

### The 21 packages
| Packages | Count (counted) | Who wrote the text | In instruction / tests |
|---|---|---|---|
| all-or-none, max-uses, key-value, env-presence, envvar-first, option-example, count-range, default-context | 8 (8), tier deterministic | Claude Code session wrote the IR spec (labelled `human-authored`) | Yes / spec names and messages |
| variadic-min, count-cap, value-pattern | 3 (3), hybrid | same | Yes / same |
| conflicts-with, duration, metavar-ellipsis | 3 (0), reference | Claude Code session wrote the whole contract | Yes / yes |
| format-test-result, missing-prerequisite-error | 2 (2), model-led | Gemini with Ollama | Yes / yes |
| pass-meta-key-factory | 1 (1), model-led | claude-cli with Ollama | Yes / yes |
| format-help-list | 1 (1), model-led | local model; code laid it out | Yes / from the model's cases |
| strip-value, trim-whitespace, trim-value-min-size-value-regex | 3 (3), hybrid | code text; gemma chose shape, names, templates by id | Chosen ids only |

So **18 of 21** (15 of 18 counted) carry AI-written free text. Whether the owner edited the hand-written specs cannot
be told from the files.

### Intent packages (7)
- The model's **scenario** is in no file under `package/` or `contract/` (30-character window match, whitespace and
  case ignored). It is only in `provenance.json` and the run records.
- The model's **choices** do reach instruction and tests: type name, parameter name, rules, template ids.
- No model description is rendered; `title`, `summary` and `doc` are code strings.

### Missing rules
`_rule_lines` has no branch for the `transform` operation. The behaviour appears in the Goal text and examples, but
not in the numbered Rules, whose order the instruction says matters. Affected: `strip-value`, `trim-whitespace`,
`trim-value-min-size-value-regex` (counted), `commalist`, `port` (intent).

## 4. Intent-synthesis names
- **Type names:** the model picks one from the fixed list `TYPE_NAMES` (`intent/menu.py:95`: Port, Slug, ByteSize,
  Percentage, Hostname, Identifier, SemanticVersion, HexColor, Quantity, CommaList, Setting, Interval, Ratio, Label,
  Endpoint, Mapping, Tag, Window), filtered to names that are new.
- **Parameter names:** from the fixed `PARAM_NAMES` lists. **Keyword names:** code-filtered lists per rule.
- **Title:** code, `"<Name>: new parameter type"`. Nothing checks that a name fits the behaviour.

| Package | Spec operation (besides reads and precedence) | Name fits? | Model's scenario (not shipped) vs spec |
|---|---|---|---|
| `label` / `Label` | validate: one of red, green, blue | no | scenario says fast, slow, balanced |
| `commalist` / `CommaList` | transform: strip | **no, does not split** | scenario asks for a list of integers |
| `hostname` / `Hostname` | parse: split env value on `,` | **no, checks no host name** | matches |
| `ratio` / `Ratio` | parse: key=value pair | **no, no ratio** | matches (key=value) |
| `port` / `Port` | transform: lower | **no, parses no port** | matches (lower-case) |

(Development run: `identifier` / `Identifier` is also one of red, green, blue.)

## 5. Fewest failing tests per wrong solution
Failing feature tests for each wrong solution, from the stored Harbor reports (tag: `evidence/validation/*/v16`,
contract hashes match the manifest).

| Package | Counted | Feature tests | Failing, per wrong solution | Minimum |
|---|---|---|---|---|
| default-context | yes | 40 | 28, 24 | 24 |
| variadic-min | yes | 53 | 17, 19, 19, 19 | 17 |
| all-or-none | yes | 66 | 50, 15, 55, 14 | 14 |
| option-example | yes | 85 | 17, 12, 12, 17 | 12 |
| count-range | yes | 70 | 3, 8 | 3 |
| format-help-list | yes | 6 | 6, 3, 6, 6 | 3 |
| count-cap | yes | 58 | 15, 2 | 2 |
| max-uses | yes | 55 | 5, 13, 22, 2 | 2 |
| format-test-result | yes | 10 | 2, 5, 5 | 2 |
| trim-value-min-size-value-regex | yes | 57 | 2, 3, 3, 3 | 2 |
| env-presence | yes | 66 | 1, 10 | **1** |
| envvar-first | yes | 63 | 4, 1 | **1** |
| key-value | yes | 64 | 11, 4, 2, 1 | **1** |
| value-pattern | yes | 51 | 1, 1 | **1** |
| strip-value | yes | 51 | 1, 1 | **1** |
| trim-whitespace | yes | 55 | 1, 1 | **1** |
| missing-prerequisite-error | yes | 17 | 1, 4, 1 | **1** |
| pass-meta-key-factory | yes | 5 | 1, 1, 5 | **1** |
| conflicts-with | no | 27 | 2, 2 | 2 |
| duration | no | 29 | 1, 1, 1 | 1 |
| metavar-ellipsis | no | 6 | 3, 1 | 1 |
| intent label | no | 59 | 2, 1, 1 | 1 |
| intent commalist | no | 57 | 2, 1, 1 | 1 |
| intent hostname | no | 60 | 6, 1, 2 | 1 |
| intent ratio | no | 63 | 4, 4, 1, 1 | 1 |
| intent port | no | 44 | 7, 1, 1 | 1 |
| dev label | no | 59 | 2, 1, 1 | 1 |
| dev identifier | no | 58 | 4, 1, 1 | 1 |

**8 of 18 counted packages** have a wrong solution caught by a single test. Guard or regression failures also occur
in count-range, default-context, pass-meta-key-factory and metavar-ellipsis (these force reward 0).

## 6. Where a model can change an output
"Replay" means from logged answers; none was run in this audit.

| Model step | Changes | Without a model |
|---|---|---|
| LLM-first flow (`generation/pipeline.py`, `drafting/chain.py`): idea, spec, tests, reference, wrong patches | whole contract | replay only (`factory generate --replay-from`) |
| Local flow (`drafting/local_flow/step.py`, `stepper/gate.py`) | idea, rules, cases, code | replay only |
| Specgen chooser (`specgen/choose.py`) | which spec, names, templates | heuristic, random, replay |
| Advisor ranker (`advisor/rankers.py`) | reference and wrong patches | heuristic, random, log replay |
| Patch writer (`synth/llm_patch.py`, `synth/model.py`) | reference | ladder without it (binding, search, advisor); otherwise no patch. No general replay found in the tag |
| Model-written mutants (`synth/llm_mutant.py`) | wrong patches | code mutants (`synth/mutants.py`) |
| World engine (`world/*`: domains, extraction, merge, fit, mapping, scenarios, safety label) | gap list and ranking inputs | replay only (`--mode replay`) |
| Promotion (`scripts/research/promote_*`) | demand merges, operation interface | replay only |
| Drafting smoke check (`drafting/smoke.py`) | no task output | not needed |
| **Intent:** ideas (`intent/propose.py`) | what gets proposed | replay; or `--source enumerator` (different ideas) |
| **Intent:** compile, repair, adapt | names, rules, templates | replay only |
| **Intent:** `needs_new_op` request | queue text only | replay only |
| **Intent:** anchor choice (`intent/code.py:81`) | where new code goes | binding if one exists; else replay |
| **Intent:** advisor ranker and writer in the code step | reference patch | `use_model=False` exists in code, but `factory run` exposes no flag |
| **Intent branch, round 1** (`irloop/propose.py`, `scripts/irloop/promote_draft.py`) | specs, drafted operations | enumerator for specs; replay |

- A **new** intent run has no fully model-free mode: `--source enumerator` still lets the code step call the model.
- Interpreter, test and instruction rendering, scoring, the duplicate gate, Lean and Harbor call no model.
- DISCLOSURE records 0 model calls in the release rebuild; Phase 5 references used the heuristic ranker there.
- `scripts/agents` runs models only to attempt tasks.

## 7. Every use of "deterministic"
**Zero uses** in: README, demo narration (`repoforge-demo`), `docs/submission/drafts/deck-content.md`
(`repoforge-overnight`, dated 25 Nov, not in the tag) and `docs/Innodata _ IDEA SUBMISSION.pptx` (an idea document
that does not mention RepoForge). If a newer deck exists elsewhere, it was not checked.

### Judgement by meaning
| Meaning | Where | Really code-only? |
|---|---|---|
| Tier "deterministic (every artefact by code or search)", count 8 | PITCH_NUMBERS 11,54,58; SUBMISSION_SET 13,22,49-56; ARCHITECTURE 149; RESULTS 142; TECHNICAL_EXPLANATION 50; FINAL_REPORT 16,90,99,116-123,274,353 | **Only the derivation.** The input spec was written by an AI session, and its prose and messages ship. SUBMISSION_SET:18 discloses the rule; PITCH_NUMBERS:54 alone reads as "no AI" |
| "spec choices ... by code or search; model choices replay" | SUBMISSION_SET 13; ARCHITECTURE 149 | Replay is reproducible, not model-free: the model made the choice |
| "tests / instruction: deterministic" | SUBMISSION_SET 49-62; DISCLOSURE 46; ui/metrics 348; FINAL_DECISIONS 19 | Rendering is code-only. Inputs are not (AI-written specs; gemma ids for the 3 specgen tasks) |
| "reference: deterministic(+search)" | SUBMISSION_SET 49-56; DISCLOSURE 47; DRIFT 39-49; compile.py rungs | Yes, from bindings; the bindings were written beforehand by sessions |
| "hybrid ... deterministic tests" | SUBMISSION_SET 14; ARCHITECTURE 150 | Test derivation yes |
| zod tier deterministic | LIMITATIONS 34; DISCLOSURE 124; PITCH_NUMBERS 162; FINAL_REPORT 353 | Derivation yes; bindings hand-written (disclosed) |
| "deterministic-first" path | ADR 447,516; IMPLEMENTATION_STATUS 95; RESULTS 34 | Yes for the factory; "no model calls" excludes the AI-written specs |
| Tier promotion, "deterministic demand score" | ARCHITECTURE 181,186,197; ADR 708,711,717; RESULTS 101; PITCH_NUMBERS 150; IMPLEMENTATION_STATUS 172 | The score is code; the items it scores came from model extraction and merges |
| Interpreter, evaluator, free-text filter, JSON, hashing, ordering | ARCHITECTURE 212,220; ADR 59,458; IMPLEMENTATION_STATUS 33,156; KNOWN_LIMITATIONS 176; V16_DECISIONS 3,9 | Yes. ARCHITECTURE 220: a model classifier follows the deterministic filter |
| "determinism" = byte-identical repeat or share of holes filled without a model | ADR 227,252,258,337,471; IMPLEMENTATION_STATUS 119,134,145; RESULTS 37; DEBUGGER_RESULTS 158,163 | Measured or code scoring. "100%" is not a claim about spec authorship |
| "Model rungs are not deterministic" | ui/content/factory.md 143 | Accurate caveat |
| Rung label in tables and UI | ui/api 423,430; factory_data 58,332,334,632; metrics 199,320; product_api 191,426; static/app.js 483,484,486; research.js 90 | Means "binding, no search, no model" for that step: accurate. `factory_data` 58 shows it as "code" |

### Other prose uses (line numbers)
docs/ARCHITECTURE 18; docs/debugger: USER_MANUAL 395, MERGE_NOTES 36, PIPELINES 50, STEPS 275,285;
docs/release: FINAL_PROGRESS 10, DRIFT 21,50; docs/trace: FINDINGS 245-258, STEPS 87, TRACE_RESULTS 61;
docs/ui/INVENTORY 76,84; evidence/VALIDATION_SUMMARY 19-26 (tier column).

### Not listed line by line (data, code, research logs; occurrences)
docs/research 3543; docs/site 843 (mostly `data.js` provenance fields); docs/release 396; contracts 155;
drafts 130; src/repoforge 79; scripts 85; tasks 60; lean 51; examples 42; tests 48; world 29; others 20.

### Labels that mislead
- specgen specs say `provenance: deterministic`, though their headers say "ranker model".
- intent specs say `spec_provenance = "search"`, though the model chose the rules and names.
- intent branch uses: INTENT_RESULTS rung column for `commalist` and `port` (code-only for the reference, accurate);
  `intent/model.py` and `portfolio.py` "deterministic, no model" (accurate); contracts' `determinism_ratio = 1.0`
  covers the reference's holes only, not the spec.
