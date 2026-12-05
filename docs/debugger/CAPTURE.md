# Capture standard

Every run of every pipeline is a **session** (`repoforge.stepper.entry`). Every executed step, at the top level or nested, records the seven fields below. Capture is on by default. `REPOFORGE_CAPTURE=0` turns it off, and only tests that need it off use it.

Code:

- `src/repoforge/stepper/capture.py`: the recorder;
- `entry.py`: runs as sessions;
- `fromhere.py`: re-run from a checkpoint;
- `verify.py`: the check;
- `maint.py`: du, gc and tags.

## Where it is stored

```
<sessions>/                         REPOFORGE_SESSIONS_DIR, else <repo>/.repoforge/sessions (git-ignored)
  _blobs/<aa>/<sha256>.z            content store: file contents, command output, prompts, responses
                                    (deduplicated across sessions, zlib-compressed, redacted text)
  <sid>/session.json                entry point, argv, parent, status, exit code, counts, models, tools, tags
  <sid>/state/<sha>.json            every state value checkpointed, by hash (shared within the session)
  <sid>/checkpoints/<n>-<step>/manifest.json            a top-level step: keys -> hashes, result, from, rerun
  <sid>/checkpoints/<n>-<flow>.<step>/manifest.json     a nested flow's step (scope = attempt / spec)
  <sid>/checkpoints/<n>-<flow>.start/manifest.json      a nested flow's initial state
  <sid>/capture/<checkpoint>.json   the step's capture tree (below)
  <sid>/capture/session.json        the environment, models and tools of the run
  <sid>/logs/run.log                what the run printed (stdout and stderr), as it printed it
  <sid>/calls/<id>.json             the model gate's calls (debug sessions and test mode)
  <sid>/verify.json                 the last `repoforge sessions verify` report
```

## The seven fields

| # | Field | How it is recorded |
|---|---|---|
| 1 | **Inputs and outputs** by hash | The state the step starts from is the `from` checkpoint, and the state it leaves is its own checkpoint. Each value is stored once, by the hash of its canonical JSON (tagged codec). The capture tree lists the step's input and output keys. A value the codec cannot store is named under `not_stored`, and `verify` reports it. **Files** come from an audit hook (`sys.addaudithook`, event `open`). A file opened for reading is hashed at once, and its content goes into `_blobs`. That includes the target repository's files at the pinned SHA when Python reads them, for example from `workspace/click-pin`. A file opened for writing is hashed before each command starts (a temp file may be gone by the end) and again when the node ends. A temp file that has been deleted keeps its last hash, marked `deleted`. Files that `git` reads inside a command reach Python as that command's stdout, which is stored. Left out: code (`src/`, `scripts/`, `tests/` `.py`, which is identified by the git commit), the virtualenv and site-packages, `__pycache__`, `.git` internals, and a session's own records. Content outside the workspace folder and the temp folder is hashed but not stored (`outside: true`). A step's printed output (stdout and stderr) is an output too, stored as a blob. |
| 2 | **Decisions** | `capture.decision(kind, candidates=[...], chosen=..., why=...)` records each candidate with its verdict. The decisions recorded are listed after this table. |
| 3 | **Model calls** | `Drafter._write` reports every call record on the current step: role, attempt, n, status, backend, model and digest, prompt hash, and the parameters (temperature, seed, candidate, Ollama options, timeout). The prompt and the response are stored as blobs. The parse result is `ok`, or `failed: <schema error>`. The checks the step applied (`gate.substep("model-try")`: problems, public-case failures) attach to the same call. In a debug session the gate's own `calls/` record holds the decision (live, edited, recorded, pasted) and the parameters actually sent. |
| 4 | **Commands** | `subprocess.Popen` is replaced, once per process, by a subclass that is inert outside a capture. `run`, `check_output` and the rest all go through it. For each command it records: argv (redacted); cwd; the names (never the values) of environment overrides; the stdin hash; exit code; duration; stdout and stderr (compressed blobs); and whether it timed out. For `docker`, `git`, `harbor` and `uv` it records the tool version. For `docker run`, `create` and `build` it records the image and its id (digest) at that moment. JUnit files and per-test results are recorded where the code reads them (`capture.tests`/`capture.file`): the research Docker runner, replay runs (cached runs too), the local flow's local checks, calibration, and each Harbor matrix run (`reward.json` and the feature and regression JUnit files). |
| 5 | **Environment** | Once per session (`capture/session.json`): <ul><li>the RepoForge git SHA, branch, dirty files and diff hash;</li><li>the git SHA of each target checkout in `workspace/`;</li><li>Python, its implementation and the platform;</li><li>every installed package (blob) plus key versions;</li><li>safe `REPOFORGE_*` and `RESEARCH_*` variables (names matching KEY/TOKEN/SECRET/PASS/AUTH/URL/COOKIE/CRED are left out);</li><li>the entry point and argv.</li></ul> At the end of the run, the models used (name → digest) and tool versions are added. Each step records its flow and its **step version**, the hash of its function's source. Seeds are in the argv, the state (the local flow's seed), the model call parameters and the decisions (`plan.grid` seed, differential seed). |
| 6 | **Status, reason code, metrics, timings** | In the step's checkpoint result and in every node of the capture tree: `status`, `reason_code`, `reason_text`, `metrics`, `started`, `seconds`. |
| 7 | **Re-run recipe** | Every checkpoint manifest has `from` (the checkpoint the step started from) and `rerun`: `repoforge sessions rerun <sid> <checkpoint>`, or `POST /api/debug/from-here {sid, checkpoint}` ("Debug from here"). |

The decisions recorded, by kind:

- `plan.grid` and `plan.cell`: every cell's score, the ties, the tie-break seed and the choice.
- `idea.filters`: per idea, each filter's verdict (tags, anchors, API surface, names exist, owners, novelty at the pin, contamination upstream, near-duplicate, size).
- `idea.novelty`: per identifier, the upstream commits found.
- `idea.ranking`: the score tuple, the rank, and dropped duplicates.
- `code.bindings`: the binding found per op, with anchors and hole candidates.
- `search-try`: a sub-step per joint filling, holding the values, the changed files, and the spec-test (public cases) result and output.
- `code.holes`: the value chosen per hole and its rung.
- `model.round`: one record per round of the model rung, with the feedback sent back (the first failing case, or why the answer was rejected).
- `tests.cases`: per case, its derivation rule (op, kind, label), public or hidden, guard or not, the invocation, and the interpreter's result (values with their sources, or the error class, op and parameter).
- `tests.differential`: the seeded rows.
- `mutant`: a sub-step per mutant, holding the mutated spec, the change, the equivalence result, the compile path and rung, the patch, the run and the killing tests. Its status is `skip` for equivalent or identical, `mutant_survived`, or `mutant_no_binding`.
- `build.wrong_patches`: which killed mutants were chosen.
- `instruction.leak_check`.
- `build.files`: every emitted file with its hash.
- `harbor-run`: a sub-step per matrix run.
- `variety.overlap`: every pair, per measure.
- `verify.gates`: the G0–G6 gate verdicts.
- `replay.target`, the replay sections (faithful, fail-to-pass, complete) and `replay.verdict`.
- `E3.arbitration`, `E.case_dropped`, `F1.targeted` and `F2.mechanical`.

The *capture tree* of a step is a node:

```
{kind, name, started, seconds, status, reason_code, reason_text, metrics, inputs, outputs,
 reads: [{path, sha, size, [stored:false] [outside] [secret] [redacted]}],
 writes: [{path, sha, size, [deleted]}],
 events: [ command | model_call | decision | tests | file | image | check | <record> | <child node> ]}
```

Large values are referenced as `{"$blob": {sha, size}}`, and state keys as `{"$state": key}`, which resolve through the checkpoints.

## Secrets and redaction

The trace library's redaction (`repoforge.trace.redact`) covers tunnel URLs, bearer tokens, API keys and password-like values. It is applied in five places:

- to stored text blobs (the blob says how many values it replaced);
- to command argv;
- to capture trees, when they are written;
- to checkpointed state values;
- to the blobs the UI shows.

A secret-named file (`.env*`, `*.pem`, `*.key`, credentials and the like; `secret_named`) is recorded as `{"secret": true}`, and capture never opens it. The settings loader still reads `.env` for the code that needs it, as before. Environment variable values are never stored for overrides, only their names.

## Runs, nesting and threads

- A CLI command or script is the one-step `entry` flow (`run`). `scripts/research/pipeline.py` is the spec-compiled flow itself.
- A flow started inside a running session checkpoints into that session (`entry.nested_engine`). That covers local-flow attempts inside `factory generate --flow local`, and the spec pipeline imported by another script.
- The current node is a context variable. In a batch run it is also process-wide, so worker threads are seen. The replay's thread pools pass the context explicitly (`capture.carry`).
- A child process (a script started by a driver script or a `.sh`) records its parent session (`REPOFORGE_PARENT_SESSION`).
- Test mode for a whole run: `REPOFORGE_GATE=recorded:<drafts run dir>` answers every model call from that recorded run. It looks a call up by (attempt, role, n), else by prompt hash, and sends nothing. The Phase 3 client then reads no settings (`LocalModel.offline`).

## Re-running a step alone

`fromhere.create(sid, checkpoint)` makes a new debug session from the step's `from` checkpoint, positioned at the step. The UI calls this "Debug from here".

- **An entry step** re-runs the same command line, **protected**: before a workspace file is first opened for writing, its bytes (or its absence) are kept, and they are put back after the step. So the original run's files are unchanged, and the re-run's outputs are recorded in the session store. Effects outside Python's own file I/O are not undone: Docker images, `git` operations in `workspace/`, and files a container writes.
  - The re-run also reads **the step's own inputs**. Any file the original step read that has changed since, or is gone, gets its recorded content back from the blob store for the re-run, and the current file is put back afterwards. Code under `src/`, `scripts/` and `tests/` is excluded: its identity is the commit, and a re-run is how you test an edit. A blob is used only if its bytes still hash to the recorded sha; text blobs are stored redacted, so one that redaction changed is listed as unavailable, never written. The step's capture opens with a `rerun.inputs` event listing what was restored and what was unavailable.
  - Example: on 2026-11-27 the `max-uses` contract was restored to its committed copy after the live run. The `task validate` re-run then failed with "contract changed since the package was built" until the step re-ran on its recorded inputs.
- **A flow step** rebuilds the flow's runtime from the checkpoint's `runtime_opts`, which every step of a nested flow carries. Sessions recorded before that change fall back to the flow's `<n>-<flow>.start` snapshot of the same scope. Local-flow options include tuning, seed, models, clone, contract roots, the drafts run dir and the output folders. The folders the state points at are copied into the session and the state's paths rewritten, so a re-run writes only inside the session. The spec is copied in, so it can be edited.
- Model calls: `gate_mode=recorded` answers from the original run's own captured calls (test mode). The default `pause` stops at each call, as any debug session does.

## Storage

`repoforge sessions du` reports each session's own folder and the blob bytes only that session references, per session and per run type. `repoforge sessions gc --keep-last N --keep-tagged [--apply]` keeps the newest N sessions, every tagged one and every running one. It deletes the other session folders and then every blob no kept session references, and it is a dry run unless `--apply` is given. `repoforge sessions tag <sid> pitch phase4-baseline` adds tags.
