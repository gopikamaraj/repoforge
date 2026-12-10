# v2.0 preview — decisions

- **V20-D1 — Base and order of work.** Worktree `repoforge-v20`, branch `preview/v2.0`, from tag `v1.9-preview`
  (e07a1aa3), started 9 Dec 2026 ~04:05 while the owner was asleep. Order: the world's version store first (version 1 =
  today's world, byte-identical; `ACTIVE`; append-only audit; revert, adopt and reset with undo), then the update pipeline
  with code discovery and the local model, then Stage 3's proofs that need no frontier model, then experiments and
  compare, then operation synthesis, then the UI. Every frontier call (anthropic, gemini, vertex) is paid or billed to
  credits, so none is made without asking; their code is tested with mocked HTTP only.
- **V20-D2 — World versions are manifests over a content-addressed store.** `world/versions/<n>/manifest.json` maps every tracked world file to the SHA-256 of its bytes; the bytes are kept once in `world/store/<sha256>` (git-stored byte-exact, `-text`). Git keeps identical bytes as one blob, so version 1 added no content: all 48 world files share their blob with their store object. The working files under `world/` are always the active version (`world/ACTIVE`), so every existing reader (fits, gaps, chooser menus) is unchanged. Revert rewrites the working files from the store and refuses if they hold unsaved changes; nothing is deleted; every action is one line in `world/AUDIT.jsonl` (time, session, action, target, reason, before, after). Not versioned: `cache/` (fetched sources, git-ignored), experiments and live model output.
- **V20-D3 — The update pipeline runs on a sandbox and writes a version at the end.** `repoforge world update`
  materialises the base version under `runs/world/<run-id>/world/`, runs the ten steps there (each saved as
  `steps/NN-<name>.json`), then stores the sandbox as version n+1 (`Store.snapshot_from`; parent = the base). An update
  moves `ACTIVE`; an experiment never does. The version carries `updates/<run-id>/` (settings, the nine step records,
  the review queue, the decision log, `REPORT.md`) and `graph/provenance.json` (who proposed and who verified each new
  domain, library, capability and merge; source URL, document SHA-256, quote, run id, decision-log path). Replay
  (`--mode replay`) re-runs into `runs/world/<run-id>/replay/` from the HTTP cache, the document cache and the run's
  decision log, and compares every step file, every sandbox file and the report byte for byte.
- **V20-D4 — Network rules in code** (`world/update/net.py`). An allowlist (api.github.com, raw.githubusercontent.com,
  github.com, registry.npmjs.org, crates.io, pypi.org); robots.txt read per host and obeyed with `*` and `$`
  wildcards (Python's `robotparser` ignores wildcards, so it would have allowed PyPI's disallowed `/pypi/*/json`: the
  parser is our own, tested); a minimum gap per host (7 s for GitHub search: 10 unauthenticated searches a minute); a
  403 or 429 stops that host for the run; a generic user agent with no personal data; no tokens, cookies or
  authorisation headers. PyPI's JSON API is therefore not used (robots.txt disallows it); npm search and crates.io are.
- **V20-D5 — Discovery ranking is code** (revised by V20-D15). First formula: score = 0.45 text (description and topics against the domain's profile: its
  description and its capabilities' wording) + 0.35 README terms (top 12 only, to bound requests) + 0.20 popularity
  (log stars). Excluded with the reason: libraries already in the world, forks, archived repositories, lists
  (`awesome-*`), and languages the world does not map. Dependency overlap is not computed (recorded, not claimed).
  Manual peers (`--peers`) are always kept if the GitHub API finds them, with provenance "person".
- **V20-D6 — The section classifier** (`world/update/sections.py`) drops, before any model sees them: files that are
  never user docs (`CMakeLists.txt`, `Makefile`, `setup.py`, licences, changelogs, contributing guides, ...), docs
  under build/CI/dev folders, sections whose heading is install/build/contributing/release/etc., and sections where
  build words are at least half the behaviour words. Every dropped section is recorded with its label and reason.
- **V20-D7 — The second check is a separate question to the local model** (per library: "which quotes, read alone,
  state their behaviour?"). It is not an independent second model; with the frontier models waiting for the owner
  (B3) it is the only second opinion available, and it is labelled as such in provenance. In `--review auto` an item
  is accepted only if code verified its quote verbatim **and** this check supports it; otherwise it waits in the queue.
  Merges are proposed by code (term overlap, v1's components at 0.15), grouped by the model (by id only), and accepted
  only if code's rule-kind check agrees; a group that would join two existing capabilities waits for a person.
- **V20-D8 — The absence fix.** The re-fit keeps v1's mechanical checks and v1's decision function, but when the
  model's verdict and the checks disagree the row's status is `review` (not the mechanical result), and the
  disagreement goes to the review queue with both sides. The v1 status is kept beside it (`v1_status`). The re-fit is
  incremental: a capability whose id and search terms are unchanged reuses the previous verdict, and a self-check
  confirms that v1's rule on the reused verdicts reproduces the previous fit.
- **V20-D9 — The local model is `gemma4:31b`.** The settings file names `gemma4:26b`; the prompt names `gemma4:31b`.
  The model name (not a secret) is overridden per run with `REPOFORGE_OLLAMA_MODEL=gemma4:31b`; the server URL still
  comes only from the settings loader (`REPOFORGE_WORLD_ENV_FILE` pointing at the v1.9 worktree's settings file, which
  was never opened or copied). A one-call probe answered in 9 s.
- **V20-D10 — Experiments are sandboxes; adopt makes the version.** `world experiment` runs steps 1-8 from `--base`
  and writes no version. `world adopt --experiment <id>` runs step 9 (the operation queue) on the sandbox and stores it
  as the next version (parent: its base), moving `ACTIVE`. Input toggles map onto the pipeline: `peers` (manual
  names), `discovery` (code), `local` (local-model extraction, second check, merges and peer-name suggestions, each
  suggestion confirmed by a GitHub lookup), `frontier` (recorded as not run, B3), `human` (a JSON file: peers,
  capabilities with library, rule, examples, source URL and quote, checked by `extract.check_capability` exactly like
  model output against the fetched and hashed source; approve/reject decisions by item id). Without `local`, verified
  libraries still enter the world (exists, docs fetched, licence recorded, as in v1's inventory rule), with no
  capabilities. Each run has its own decision log, so no experiment reuses another's answers; fetched clones are
  reused from the cache and recorded per library (`documents_reused_from_cache`; `--refetch` re-clones).
- **V20-D11 — Demo base and reset.** `world demo-base --domain <id> [--version n]` records the base in
  `world/DEMO_BASE` (outside versions). `world reset-demo --domain <id>` marks that domain's unadopted experiments with
  a `DISCARDED` file (their records stay; nothing is deleted), rewrites the working world to the base and checks every
  working file's hash against the base manifest. Adopted versions are kept. Every action is in the audit log.
- **V20-D12 — jsoncpp gets its first world fit from the world's own cached clone** (jsoncpp 1.9.8, fetched by v1 as a
  JSON-domain peer, MIT OR Public-Domain), with the generic C++ adapter and the domain given
  (`dom:json-parsing-and-serialisation`). This is a world-engine fit (capability map), not v1.9's tree-sitter surface
  for the factory, which still does not exist (B1 narrows to that).
- **V20-D13 — The JSON domain is not new.** Version 1 already has `dom:json-parsing-and-serialisation` (gson, jsoncpp,
  nlohmann-json, rapidjson, serde, serde-json: 6 libraries, 4 languages, 43 capabilities). Stage 3.2's "the domain is
  created" therefore cannot be met as written without a duplicate domain; Stage 3.2 runs on the existing domain with
  discovery only, and the new-domain path (`new:"name"`, the local model defines it) is shown separately.
- **V20-D14 — Catalogue version 1 is the existing catalogue, ported by reference.** `catalogue/versions/1/ops/<op>/`
  holds byte-identical copies of the three extension packages (`count_value`, `callable_default`,
  `wrap_bulleted_list`) and the click bindings, with `plugin.json` naming each file's role (the layout's `cases.py` is
  the package's `deriver.py`) and the in-tree file it equals; `manifest.json` lists the core operations by the SHA-256
  of the IR modules that define them. The packages import themselves by absolute module path, so the in-tree package is
  what loads; `catalogue.check_port()` proves file identity (23 files identical, core modules unchanged), and the v1.9
  regression proves identical derived tests, Lean results and packages. A physical move of the core operations into
  plug-ins was not attempted: it rewrites the IR and is the riskiest change in the prompt, with no owner awake.
- **V20-D15 — Discovery relevance comes from READMEs** (after the first live run, `s31-cli`, stopped at fetch: it kept
  ripgrep, bat, fd, microsoft/terminal, pm2 and others, popular command-line *tools*, because the broad
  `topic:command-line` query plus popularity outweighed relevance). Now: TF-IDF over the cached READMEs of every
  library in the world gives one centroid per domain; a candidate's README must be closer to this domain's libraries
  than to any other domain's (ripgrep lands in regular-expression engines, bat in logging, terminal in unit testing;
  urfave/cli, oclif, go-arg and yargs land in command-line parsing). Score = 0.70 README similarity + 0.15 text + 0.15
  popularity. The `topic:command-line` guess is gone; npm candidates default to javascript. Known false positive:
  pallets/flask scores as command-line parsing (its README shares the Pallets boilerplate with click's).
- **V20-D16 — The Stage 1c sandbox.** Model-written Python runs only in a container made from an existing local
  Python 3.12 image (none is pulled or built): `--network none`, `--read-only` root, 64 MB `/tmp`, 512 MB memory,
  1 CPU, 64 processes, user 65534, a wall-clock limit, the plug-in and the harness mounted read-only. Hypothesis
  6.170.26 is mounted read-only from a private copy of the project's environment; its wheel carries a Windows-only
  native module, so in that copy only (the venv is untouched) the three native helpers it uses (version string, float
  bit helpers, `cathetus`) are replaced by pure-Python stand-ins, checked against the native functions by a unit test.
  Before anything runs, an AST lint allows only whitelisted standard-library imports and forbids eval/exec/open,
  reflection and global state; a text lint keeps the Lean file to core Lean (no import, IO, #eval, macros, axioms,
  sorry, admit, native_decide). Lean builds on the host only after that lint; the I/O harness is written by code.
- **V20-D17 — The plug-in contract is typed** (`FIELDS`, `INPUT`, `OUTPUT` over str/int/bool/list[str]/list[int]),
  read from `schema.py`'s AST, never executed on the host. That lets code turn seeded inputs into Lean literals and
  Python results into Lean `repr` text, so the evaluator comparison needs no JSON parsing in Lean. A hand-written
  plug-in (`tests/fixtures/v20ops/clamp`) passes checks 1-5 end to end, so a model's failure cannot be blamed on the
  harness. Check 6 (factory proof) is not wired: the chooser menus cannot yet include a catalogue plug-in (B5); a
  draft that passes checks 1-5 stops there and is recorded, never adopted.
- **V20-D18 — Frontier providers (Stage 2).** `world/providers.py` holds one client per provider with the v1.8.5
  contract (JSON output: Anthropic through one forced tool, Gemini and Vertex through `responseJsonSchema`;
  temperature 0). House keys come only through the settings loader; Vertex uses Application Default Credentials (the
  VM's metadata server), with project and region recorded. A visitor key is handed in by the caller and is never
  written: `model-calls.jsonl` records provider, model, credential kind ("house", "visitor key", "vertex ADC"),
  prompt hash and tokens, and the answer goes in the same decision log, so replay needs no key (tested: the key
  appears in no file). Errors are classified (invalid, no-credit, rate-limited, unavailable, bad-request) and
  scrubbed. When the frontier source is on, it answers every model question alone and provenance says "frontier
  model (provider model)". The house credential is used only when the owner sets `REPOFORGE_ALLOW_PAID=1`;
  otherwise the run records "not run (B3)". No live smoke test was run: every frontier call is paid or billed to
  credits (B3).
- **V20-D19 — `world update --resume`.** A live run that stops before its report (the shared Ollama server dropped
  `s31-cli-c` after 46 calls) continues with its saved settings and base; recorded answers are reused, so no question
  is asked twice. Each resume is logged in `resumed.jsonl`.
- **V20-D20 — Discovery v2, versioned per run.** The first Stage 3.2 run (`s32-json`) showed three faults: the
  GitHub text query used every word of the domain name ("JSON parsing and serialisation": 0 hits in every
  language), the only topic guess was the whole name, and registry finds were kept with no star count (crates.io's
  fuzzy search gave an Elasticsearch client, a numeric type and an e-mail type). Version 3 recorded those 4 crates as
  libraries; I reverted ACTIVE to 2 (version 3 stays in the store and the audit log). v2 builds short queries from the
  name's content words in US spelling (`json parsing serialization`, `json parser`, `json serialization`), adds
  head-word topics (`json-parser`, `json`), confirms every registry find by a GitHub lookup (exists, not a fork or
  archived, at least `--min-stars`), and counts drops by reason kind. The algorithm number is stored in each run's
  settings (`discovery_v`); a run recorded before v2 has no field and replays with v1, so old runs stay
  byte-identical.
- **V20-D21 — Review decisions are review runs.** A person's approve/reject on a run's queue (`world review`, or the
  page) starts `<run>-r<k>`: the source run's settings and base, a copy of its recorded answers (no question is asked
  twice) and the decisions as human input. Capability and merge decisions use the existing approve/reject lists;
  absence decisions take the model's verdict (approve) or keep the mechanical one (reject) and are recorded as
  `decided_by: person`. A review of an update may replace that update's own version while it is active; each
  decision is in the audit log with the anonymous session label.
- **V20-D22 — The UI's sessions and keys.** The server sets an anonymous random session cookie (HttpOnly,
  SameSite=Strict, Secure behind HTTPS). The audit log records only a hash label of it. Visitor keys live in an
  in-memory store keyed by that session (2 h inactivity, forget, restart clears; pickling refused); a world job gets
  the key in its child process's environment, which the child removes at once. With `REPOFORGE_PUBLIC=1` the server
  accepts only the world, operation, settings and creation POST routes.
- **V20-D23 — The World engine pages.** One page script (`static/world.js`) adds the "World engine" function and the
  Settings page to the existing shell. Choices: every count is read from the active version's files and carries its
  source file; jobs stream their step files over SSE and only the page that started a job holds its cancel key; the
  global actions (revert, adopt, reset) are refused while a job runs; reset asks for a second click on the same
  button instead of a browser dialog; one shared model-source selector (code first) lists every source with a live
  dot and the reason when it cannot be used, and each page says which sources it accepts (Create and drafting: code
  or the local model only, so a paid call cannot start from them). Bar widths are set through the CSSOM because the
  page's CSP forbids inline style attributes.
- **V20-D24 — Browser checks run the real pipeline on a scratch world.** `scripts/v20/ui_e2e.py` starts the real
  server on a copy of the world (cache left out) and runs world jobs through the real 10-step pipeline with the unit
  tests' scripted model and mocked HTTP; providers are faked and keys are fake. So the checks cover the server,
  sessions, lock, SSE and the pipeline end to end, without network, model or cost. Playwright comes from the local
  uv cache (`uv run --offline --with playwright`); nothing was downloaded.
- **V20-D25 — v2.0's repository names moved into `adapters/world_targets.py`.** The full unit suite caught v2.0
  code naming the re-fit targets in core modules (refit targets, default `--targets`, the UI's repo list, the
  draft's binding file and key, the sandbox image prefix), against the standing rule that repository knowledge lives
  in `adapters/` only. They moved there with identical values: the draft prompt's SHA-256 is unchanged, so recorded
  draft answers still match; the Gaps page now takes the repository list from the server. Two test edits, both
  stated: `test_world_agnostic` treats "requests" as a plain word (the network module counts HTTP requests; the same
  exemption as "validator"), and the committed-versions test takes its exclusions from the store's own `UNTRACKED`
  list (it had a hand copy that lacked `DEMO_BASE`).
- **V20-D26 — Draft retries name the failed check; drafts run only on the model they name.** A retry that repeats
  the same generic prompt wastes attempts (the decision log returns the recorded answer for an identical prompt).
  From `retry_v` 2 the retry quotes the rejection reason and how JSON text is written; old runs keep `retry_v` 1 and
  replay unchanged. A live local draft checks that the settings configure the model named in `--model` and stops
  otherwise. No check was loosened.
- **V20-D27 — The Gaps page ranks gaps from the active fit.** `gaps/` holds v1's ranked lists and updates do not
  rewrite it; rather than change what step 8 writes (every recorded run would then replay differently), the page
  computes the ranking from `fits/` and `studies/` of the active version with `refit.gap_rows`, the function step 8
  uses. So the page follows revert and forward with no extra state.
- **V20-D28 — Discovery v3: a new domain is ranked against its own definition.** Relevance by README closeness needs
  a centroid per domain, and a new domain has none, so v2 dropped every candidate. v3 seeds the centroid from the
  domain's name (weighted x3), description and in-scope list, and for that domain only ranks by the seed score
  instead of applying the closeness test; step 2 records which profile it used. Domains with libraries are
  unchanged. Versioned per run (`discovery_v` 3); v1 and v2 runs replay byte-identically.
- **V20-D29 — No absolute paths in recorded check output.** Lean's errors named the attempt folder by its absolute
  path; the text is recorded and fed into the next draft prompt, so a replay (in another folder) rebuilt a different
  prompt and stopped, and a local path reached the model. From `retry_v` 3 the output names `lean/…`; older runs
  replay by mapping the replay folder back to the live one, so their recorded prompts are rebuilt exactly.
- **V20-D30 — B8 fixed: the draft contract says the binding is linted Python.** All 6 safety stops of `s35-31b-*`
  were `bindings/click.py: syntax error line 1`: the contract called the file "text", the lint parses every `.py`.
  From `retry_v` 4 the contract line reads: a Python file holding only a module docstring and `#` comments (what the
  shipped bindings are). The lint is unchanged. Older runs keep the old line (contract SHA 3cb5edf1), so their
  prompts replay; `s35-31b-1..3` re-checked identical after the change. Re-measured as `s35-b8-1..3`.
- **V20-D31 — A reviewer may state an absence verdict.** Review offered only "the model's verdict" or "the mechanical
  one". In 17 of 96 absences both were wrong (the target has the feature in full, e.g. zod `.readonly()`, click
  `--x/--no-x`); choosing the nearer side still left 10 false gaps (version 9). `world review --verdict
  q:...=full|partial|absent|undetermined` (absences only; one decision per item; audited as "verdict stated by a
  person"); refit records `decided_by: person (stated verdict: <status>)`. Approve/reject are unchanged.
- **V20-D32 — A person's absence decision carries into later fits.** After the review (version 11), the next update
  (`retry-on-v11`, version 12) re-queued all 96 decided absences: refit read decisions only from its own run's human
  input. From `refit_v` 2 a decided row keeps its status while it is the same disagreement (same search terms, same
  model verdict, same mechanical verdict); any change sends it back to review. Old runs record `refit_v` 1 and replay
  unchanged (retry-on-v11 re-checked: 150 files identical).
- **V20-D33 — Corrections are new versions, never rewrites (`world correct`).** Correction C1 (owner's answers,
  9 Dec 2026): the owner entered none of the items recorded as "person". The Claude Code session chose the 5 peers
  and wrote the 2 human-entered capabilities, and it decided the 3 review runs. C1 relabels them `Claude Code session
  (at the owner's request)`: 5 applications, 2 capabilities, 18 review approvals (with an honest `verified_by`: the
  model's separate check did not support them) and 96 absence rows. It also removes 5 wrong discovery finds, each
  with its reason, plus the 7 nestedtext-only capabilities left with no library. Result: version 15; gaps unchanged.
  The original run records stay as they were. The UI shows the label and a "decided:" badge. `world review --by`
  records who decided, from now on. Replay of an adopted experiment now repeats the adoption's step 9: s36-d had
  failed replay on that one step since it was adopted.
- **V20-D34 — Human input records who typed it (C2).** `world experiment` takes `--entered-by person`; without it, a
  command-line run records its human-input capabilities as `proposed_by` "Claude Code session (at the owner's
  request)" and `verified_by` "code (verbatim quote); entered by Claude Code session (at the owner's request)". The UI
  passes `--entered-by person`, so a visitor's capabilities say "person". The setting is kept in `run.json`
  (`entered_by`); runs recorded before it have none and replay unchanged. The run's `session` could not be used: UI
  update and experiment jobs also record `session: cli` (only the audit log names the UI session). The internal
  `proposed_by: person` marker in the extraction record stays, because review and merge rely on it.
- **V20-D35 — Gap coverage is computed by code (world version 17).** The Gaps page read `world/mappings/<repo>.json`,
  written in world v1 by a model mapping each gap onto the set-B shapes, before the v1.9 operations. Every click gap
  showed "not covered", and "Create a task" quietly fell back to another gap. `repoforge.world.update.coverage` now
  recomputes the mappings from the factory's own rules (`intent.gates.GAP_FIT`, `GAP_ANSWERS`) and the operations the
  menu assembles for them, with no model. A gap is covered exactly when `--gap` is honoured: the factory has a rule
  kind for it and its repo model holds it open with peer evidence. A repository the page cannot create for covers
  nothing. Version 17 ("coverage recomputed for the v1.9 operations") was made through `world correct` with
  `recompute_coverage`, so it has a run folder and replays byte for byte. The fits are unchanged: they do not depend
  on the catalogue. "Use this gap" is offered only on covered gaps.
- **V20-D36 — The catalogue's effect tags are one source; a failed create run says why.** Operation effect tags were
  in two hard-coded maps: `irloop/brief.py`, which lacked `config_lookup` and `default_rule` and so crashed every
  create run with `KeyError`, and `world/guard.py`, which tagged `activate` "reads-env". They now live in one module,
  `ir/effects.py`, keyed to the IR's `Operation` union (`catalogue_kinds`); a missing entry raises `CatalogueError`
  naming the operation. They are not in `ir/models.py` because the operations catalogue's version 1 pins that file by
  hash (the core stays byte-identical), which is also why `OP_KINDS` there still lacks `default_rule`; the union is
  the authoritative list. `activate` is "pure" (it states what one flag occurrence stands for); the guard's set of
  catalogue effects is unchanged. When a factory run fails, Create a task shows its last error line with paths cut to
  file names, not only the exit code.
- **V20-D37 — Lean on the demo VM (preview only).** elan and `leanprover/lean4:v4.36.0` are installed for the
  services' account, and `lean/` is built once in `~/repoforge-preview` (git-ignored `.lake` cache), so the create
  gates and Run it's Lean step run there. The submitted release's UI never calls Lean, so the main site is
  unaffected; its checkout was not touched.
  The live proof (10 Dec) found that the preview had never been set up to build a spec made on the page; three
  more pieces were added for the preview only, all outside git:
  - `workspace/click-full` (the factory's packaging clone, `docs/research/ir-loop/repos.json`): a local copy of the
    VM's own full click clone (`git clone --no-hardlinks workspace/click`), detached at
    `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` (click 8.5.1, 3388 commits); no network fetch.
  - The two base images the click adapter pins, pulled by exact digest (pull only, nothing built or retagged):
    `python:3.12-slim@sha256:37fc60d303cb9294d3718b5b48998a0210bb1c73611c1399ef5eb7964c0536e5` and
    `ghcr.io/astral-sh/uv:0.13.1@sha256:4a1f3666816dafadd20ceb71eac9a7d56d7ef30279f7d64048519ab901ada336`.
  - The preview's proxy block lets one more POST route through, `/api/made/lean-recheck` ("Re-check in Lean",
    V20-D38). The Caddyfile was backed up first, validated, and reloaded gracefully; only that line of the
    preview block changed, and the main site's block is byte-identical (sha256 of its lines, before and after).
- **V20-D38 — Lineage of a spec made on the page.** Block 2 shows, for each page-made spec, the gap (with the
  active world version's mapping row for it), the operations in the spec (the gap's own operations marked), the
  spec's path and hash, its Lean certificates and the Harbor runs with their rewards. Everything is read from the
  run's own records (`ui/lineage.py`, `GET made/lineage`); nothing is recomputed. "Re-check in Lean"
  (`POST made/lean-recheck`) kernel-checks the stored certificate module again with the server's Lean, one at a
  time, and writes `code/<pid>/lean-recheck.json` beside the build record; the stored manifest is never rewritten.
  Like `runner/start`, the re-check is not a public-mode route. It is one job on the server: it is refused while
  a run (Build and validate) holds the runner's job lock, while containers run, or while a create job runs; it
  holds the runner's job lock while it runs (so Build and validate is refused), and Create a task refuses while
  it runs, since both use `lean/`'s build folder. A stopped Docker daemon does not block it (it needs no
  Docker). Per session it is rate-limited like the world engine's jobs (6 a minute); without a session it is
  refused.
- **V20-D39 — Two portability fixes found by the VM proof.** The Docker wait read free RAM through PowerShell, so on
  the Linux VM every build from block 2 stopped with `build_error` (`FileNotFoundError: 'powershell'`); Linux now
  reads `MemAvailable` from `/proc/meminfo`. The Lean manifest recorded the spec's absolute path; `certify_into`
  now records it relative to the checkout (`portable_path`), as its other paths already were.
  A third gap stopped the full build on the VM: its sanity and wrong-solution runs use the research test image
  `research-click-env:8.5.1` (`adapters/click_bindings/dockerrun.py`), which was never on the VM, so they returned no
  results and the build stopped at `fewer_than_2_strong_wrong_solutions`. At the owner's request (10 Dec) the VM's
  existing click environment image was tagged with that name (`docker tag`; no build, no download):
  - image `sha256:f631bdae416e1659df22e8243a1c876dae76fce8784484365bd02b28d912a1a1`, built by the factory from the
    click adapter's environment Dockerfile, sha256 `93e59399452dcbb6e789232718f98d199ea295f8cd63ff0c77746689f1be2a92`
    (the current recipe, since release Stage 3, commit 18e71c59);
  - the phase 0 notes record `research-click-env` as built from the same file at commit 5c338d72, sha256
    `ba162a23c69b9a6ccc029c6a9f5ac44d756aa88981fb8113b97be0c9b676f400`. The two differ only in this:
    ```diff
    - && apt-get install -y --no-install-recommends git ca-certificates less \
    + && apt-get install -y --no-install-recommends git=1:2.47.3-0+deb13u1 ca-certificates=20250419+deb13u1 less=668-1 \
    +RUN useradd --uid 1000 --user-group --create-home --shell /bin/bash agent \
    + && chown -R agent:agent /app \
    + && git config --system --add safe.directory /app
    ```
    (the same three packages at pinned versions, and an `agent` user owning `/app`; no `USER` line, so tests still
    run as root; same base image, uv, click commit and locked test dependencies);
  - check 2, before the tag, on proof B's gated tests (84 tests, hash equal to the gate's) in that image: the pin
    without a patch fails 84/84 feature tests, the reference passes 84/84, and click's own tests pass both times
    (2425 passed, 25 skipped, exit 0). Record: `docs/post-submission/live-proof-20261210/check2-research-image.json`.
  - Undo: `docker rmi research-click-env:8.5.1` (removes the name only; the image stays under its factory tag).
