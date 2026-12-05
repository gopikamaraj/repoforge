# Step 3b results: a local-model-only generation flow

**Outcome:** the target was not met.
- The local flow (`repoforge factory generate --flow local`, Ollama only, no paid calls) ACCEPTED **1 of 15** attempts in the counted run. The target was 4.
- The accepted task is `click-format-help-list`. Harbor validation: oracle 1, nop 0, all 4 wrong patches 0, oracle repeat 1.
- The run took 181.1 min and 709 model calls.
- Five earlier starts of the same run were stopped to fix flow bugs (§5). With them, the local flow spent **912 calls and about 288 min** for its one accepted task.

The counted run is `drafts/20261125T153113Z-generate-0bb11d`:
- seed 5, `--count 4 --max-attempts 15`, validation on;
- primary model `gemma4:26b`, `num_ctx` 65536;
- thinking only for the B and C2 steps.

Its evidence:
- the report: `factory-report.md`;
- per-attempt entries: `progress.md`;
- the per-step table: `step-table.md`;
- the variation report: `variation.md`;
- the console log: `run-console.txt`;
- Harbor validation: `validations/click-format-help-list/`.

## 1. The flow

```mermaid
flowchart TD
  A["A: context pack (code)<br/>area API facts, 5 anchors, style examples"] --> B
  B["B: idea, best of 8 (model, thinking)<br/>code filters: tags, anchors, novelty, duplicates; deterministic score"] --> C1
  C1["C1: API signatures (model)<br/>checked against the idea's new names"] --> C2
  C2["C2: given/when/then rules (model, thinking)<br/>concrete literals, no vague words"] --> C3
  C3["C3: typed cases per rule + guards (model)<br/>code assigns ids; the first normal case per rule is public"] --> C4
  C4["C4: instruction rendered by code<br/>public cases only"] --> D
  D["D: reference, best of 3, up to 5 repairs (model)<br/>must pass the public cases in Docker"] -->|"stalled on the same public case"| D3["arbitrate those cases (majority of 3)"]
  D3 --> D
  D --> E["E: tests rendered by code<br/>nop must fail, reference must pass, regression suite kept"]
  E -->|"a case fails with the reference"| E3["E3 arbitration: fix the reference / correct the case from the rule's literals / drop the case<br/>at most 20% dropped; every rule and kind stays covered"]
  E3 --> E
  E --> F["F: one targeted wrong patch per rule (model) + mutants (code)<br/>a surviving wrong patch triggers a gap-fill case (at most 2)"]
  F --> G["G: contract, task build, Harbor validate (unchanged factory)"]
```

Code owns everything mechanical:
- ids, visibility, rendering, test tags and run order;
- every check, and every decision to drop, correct or reclassify a case.

The model fills only small JSON-schema gaps. Each answer is checked by code and retried with the exact error: temperature 0, then 0.4, with best-of samples at 0.7. ADR-028 records the design.

## 2. Per-step table (counted run)

A "gap" is one thing the model had to fill. "First-try pass" means code accepted the first answer.

| Step | Calls | Gaps | First-try pass | Pass after retries | Avg tries per gap | Avg context use | Avg latency s | of which model load s | Infra retries |
|---|---|---|---|---|---|---|---|---|---|
| B-idea | 139 | 120 | 106/120 (88%) | 120/120 (100%) | 1.16 | 15.6% | 28.9 | 0.1 | 0 |
| C1-api | 49 | 45 | 43/45 (96%) | 43/45 (96%) | 1.09 | 2.7% | 2.0 | 0.0 | 0 |
| C2-rules | 56 | 43 | 32/43 (74%) | 42/43 (98%) | 1.30 | 8.4% | 19.3 | 0.2 | 0 |
| C3-cases | 104 | 63 | 39/63 (62%) | 49/63 (78%) | 1.65 | 3.9% | 3.5 | 0.2 | 0 |
| C3-guards | 24 | 15 | 9/15 (60%) | 12/15 (80%) | 1.60 | 2.4% | 2.9 | 0.1 | 0 |
| C3-gap | 3 | 3 | 3/3 (100%) | 3/3 (100%) | 1.00 | 2.6% | 1.2 | 0.0 | 0 |
| D-reference | 262 | 84 | 35/84 (42%) | 40/84 (48%) | 3.12 | 5.9% | 4.3 | 0.0 | 0 |
| E3-arbitrate | 64 | 57 | 51/57 (89%) | 56/57 (98%) | 1.12 | 0.7% | 1.9 | 0.0 | 0 |
| F1-wrong | 8 | 6 | 2/6 (33%) | 3/6 (50%) | 1.33 | 1.4% | 2.0 | 0.0 | 0 |

E1 (setup repair) was never needed.

**Where the 45 ideas stopped** (each attempt tries up to 3 ideas):

| Stopped at | Ideas | Main causes (from the logged checks) |
|---|---|---|
| C3 cases | 17 | The cases are not well-formed. Across all C3 retries:<br>• 27 times an expected value that is not a literal;<br>• 27 times a call case without `expr`;<br>• 21 times a `TypeError` case that the pin also raises;<br>• 21 times two cases with the same input;<br>• 18 times a CLI case with no `cli` command;<br>• 11 times a case that mocks the function under test (`prompt`). |
| D reference | 12 | 154 of the 262 failed D rounds were real failures of a public case. The rest were edits that did not apply or imported names that do not exist. |
| E3 limits | 10 | Dropping a disputed case would leave a rule or kind uncovered, or exceed 20% of the cases. |
| F wrong patches | 2 | A targeted wrong patch survived even after gap fills. |
| C1 / C2 | 3 | The signature or rules did not pass their checks after 3 tries. |
| **ACCEPTED** | **1** | `format-help-list` |

Per attempt, the ending stage was C3 for 7 attempts, D for 3, E3 for 3 and F for 1. One attempt was ACCEPTED.

**Arbitrations and gap fills.**
- 17 cases went to arbitration: E3-arbitrate made 64 calls, taking the majority of 3 samples per case.
- 3 gap-fill cases were written.
- The accepted task needed neither: it has 0 arbitrations, 0 gap fills, 0 dropped cases and 0 setup fixes.

**Thinking.** 21 thinking tries used their whole output budget without answering; they were retried without thinking (§4).

**Servers.**
- 663 calls ran on the primary server (`gemma4:26b`) and 46 on the second (`gemma4:31b`), which was used while another client's models held the primary.
- No call needed an infrastructure retry.

## 3. Comparison

| Run | Flow and drafters | Attempts | ACCEPTED | Rate | Model calls | Calls per accepted | Wall min | Min per accepted | Paid cost |
|---|---|---|---|---|---|---|---|---|---|
| Step 3 runs 1+2 | direct; Ollama gemma4:26b (Gemini fallback never used) | 20 | 0 | 0% | 121 | n/a | 22.6 | n/a | $0 |
| Step 3 run 3 | direct; Gemini (Ollama fallback) | 9 | 2 | 22% | 72 | 36 | 184.3 | 92 | $2.06 recorded; owner's bill > ~$5.30 |
| Step 3 run 4 | direct; claude-cli spec + implement, Ollama tests + adversary | 2 | 1 | 50% | 21 | 21 | 13.6 | 14 | $0 (subscription) |
| **Step 3b** | **local flow; Ollama only** | **15** | **1** | **7%** | **709** | **709** | **181.1** | **181** | **$0** |
| Step 3b incl. 5 superseded starts | as above | 19 | 1 | 5% | 912 | 912 | ~288 | ~288 | $0 |

What the comparison shows:
- **With the same local model, the local flow is better than the direct flow.** Direct runs 1 and 2 accepted 0 of 20, and their adversary step never produced a caught wrong patch. The local flow accepted 1 task, and validated it with 4 wrong patches.
- **It is not competitive with a frontier drafter.** It needs about 20 times the calls of Gemini per accepted task, at a similar wall time and no money.
- **The bottleneck moved.** In runs 1 and 2 the local model failed at writing whole test modules and implementations. In the local flow, code rejects most bad output early (C3) and D still fails often. But no ACCEPTED-blocking failure comes from malformed test files any more.

## 4. Surprises

1. **Greedy thinking loops.** At temperature 0 with thinking on, gemma4:26b sometimes repeated one line until it hit the 12,000-token output cap, and returned an empty answer. This happened 21 times in the run. The step loop now retries such a try without thinking.
2. **A shared GPU.** Another client's models (`qwen3-vl`, `gpt-oss:20b`, `bge-m3`) kept evicting gemma4 from the primary server:
   - each call paid 30-75 s to reload the model;
   - one call hit the 600 s timeout;
   - one call got Cloudflare 524.

   Two fixes followed:
   - model-load seconds are reported per call;
   - calls fail over to the owner's second server (`OLLAMA_BASE_URL2`, `gemma4:31b`) when the primary is busy.
3. **The arbiter contradicted itself.** One sample's reason said the case was wrong, but its verdict said the implementation was. A single verdict is now replaced by the majority of 3.
4. **Novelty false positives.** "Did upstream already do this?" matched any later commit that changed the word `file`. For a new parameter, the search is now scoped to its owner function. The real later addition, `CliRunner.invoke(context_settings=)`, is still caught.
5. **Tests that closed the process's stdout** broke pytest's capture for every later test. Each rendered test now runs with its own standard streams (`@own_streams`). A fixture does not work, because pytest resets `sys.stdout` at the start of each call.
6. **A SyntaxWarning** (subscripting a lambda) became a collection error under click's `filterwarnings = error`. Cases are now compiled with warnings as errors.
7. **Odd but consistent behaviour can be accepted.** The accepted task's rule R2 expects a wrapped item to repeat its bullet on the continuation line (`'- a long\n-  item'`). The rule states this literally, and the tests and reference agree. It is unusual formatting, not a defect of the oracle.

## 5. Run history (how the counted run came to be)

| Run | What happened | Fix (commit) |
|---|---|---|
| dev1-dev4 (`drafts/dev/*-stopped-dev*`, `20261125T065651Z…`) | Shakedowns without Harbor. They found:<br>• a literal `pkg` in the prompts;<br>• bare-string values;<br>• builtin exceptions that need no message;<br>• public cases that no implementation could pass;<br>• callees that D could not see. | `b4cf31c`, `4e28f89`, `491dadb`, `89553b5` |
| `…f57f6f-superseded-novelty` | Novelty false positive on `file` (still in B) | `7bf4e9b` |
| `…846628-superseded-arbitration` | `'，1'` quoted into a string; a self-contradicting arbiter | `668ece4` |
| `…267c97-superseded-imports` | An existing indented import of a private module treated as new and unknown | `22f2635` |
| `…d52c2b-superseded-streams` | a01 REJECTED: cases closing `sys.stdout` broke pytest | `cc7e37c` |
| `…ef464d-superseded-imports-submodule` | a01 and a02 REJECTED: a SyntaxWarning failed collection; `click.shell_completion` was not imported | `155d0d8`, `4394fae` |
| **`20261125T153113Z-generate-0bb11d`** | **counted run: 1/15 ACCEPTED** | n/a |

- The four attempts finished in superseded starts were all REJECTED. Each is logged in `progress.md`, with a note at each restart.
- No generated contract or package was edited by hand (`MANUAL_EDITS.md`).

## 6. The accepted task: `click-format-help-list`

- **Cell:** feature / help-formatting / state / new-function / 2 rules.
- **API:** `click.format_help_list(items, bullet='-', indent=2, width=78) -> str`.
- **Reference:** +23 lines in `src/click/formatting.py` and `__init__.py`.
- **Cases:** 6, of which 2 are public examples in the instruction.
- **Wrong patches** (all scored 0):
  - 2 targeted, one per rule;
  - 2 mechanical mutants: `return None`, and a removed `lines.append`.
- **Harbor:** validation `20261125T162936Z-81b3be`, 586 s: oracle 1, nop 0, the 4 wrong patches 0, oracle repeat 1.
- **Cost:** 52 model calls, 18.6 min end to end (B 3.5 min, validation 9.8 min).

Variation over all 9 accepted click tasks (5 hand-written in Step 2, 4 generated) is in `variation.md`:
- 3 task types, 7 areas, 10 rule kinds and 4 API surfaces;
- the new task shares only `src/click/__init__.py` (its export line, `<module>`) with `duration` and `missing-prerequisite-error`; no other task touches `formatting.py` or its function, and its test API does not overlap any other task (Jaccard 0.00).

## 7. Limitations

- **One accepted task is not a rate.** With 1 of 15, the acceptance rate has a wide interval, and one seed and one cell plan were used.
- **The counted run's code is the result of fixes found on earlier starts of the same seed.** The later cells (a02 to a15) were not seen before the run. Cell a01 had been attempted in earlier starts.
- **Mixed models.** 46 of 709 calls ran on `gemma4:31b` (second server), the rest on `gemma4:26b`.
- **Out of scope.** Interactive behaviour (prompts, editors, terminals), bugfix cells and repositories other than click were not attempted. See `KNOWN_LIMITATIONS.md`.
