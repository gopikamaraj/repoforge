# Extras: fresh sealed instances, training pairs and per-rule scores

Branch `research/extras`, from tag `v1.7.1-submission`. Nothing here is a task, is counted, or changes the submission. No model was called and no web was used. Written Thu 3 Dec 2026.

## What was built

- `repoforge instance new --task <id> --seed <n>` and `instance list`: re-fills a spec's names, limits and messages by seed, then runs the unchanged spec-compiled pipeline (search rung only), Lean, two builds and the official Harbor runs.
- `repoforge export pairs --out dist/pairs/`: chosen/rejected pairs and scored agent patches (`dist/` is git-ignored; README copy and 3-record samples are here).
- `repoforge score --task <id> --patch <file> | --junit <report>`: a per-rule score card with the official reward.
- Small supporting changes: `task.toml` gains `instance_of`, `instance_seed`, `instance_slot_changes`, `counted = false` only for a contract that declares them; research containers take a name prefix.

## Instances (`evidence/A-instances.md`)

| instance | parent | what changed | Lean | two builds identical | nop | oracle | wrong solutions below 1.0 |
|---|---|---|---|---|---|---|---|
| `max-uses-i101` | max-uses | 2 keywords, option, 2 limits, 2 messages | 65/65 | yes | 0.0 | 1.0 | 4/4 |
| `max-uses-i202` | max-uses | 2 keywords, option, 2 limits, 2 messages | 65/65 | yes | 0.0 | 1.0 | 4/4 |
| `envvar-first-i101` | envvar-first | 2 option names (keyword unchanged) | 67/67 | yes | 0.0 | 1.0 | 2/2 |
| `envvar-first-i202` | envvar-first | 2 option names (keyword unchanged) | 67/67 | yes | 0.0 | 1.0 | 2/2 |

Each instance's op graph hash equals its parent's; its new names are absent from click at the pin and from every shipped instruction and test.

## Pairs (`evidence/B-pairs-and-scores.md`)

- 60 task pairs: deterministic 24, hybrid 16, model-led 13, reference 7 (53 from the counted tasks).
- 30 agent records from the counted runs: 10 `alternative_correct`, 20 `rejected`. Patches only. The scan dropped 0 records.

## Do a wrong solution's failures fall on its target rule?

On the counted tasks, 51 wrong solutions name a rule (2 mechanical ones do not). **45/51** fail at least one test on that rule, **25/51** fail only on it, and **102 of 237** tagged failing tests (43%) are on it. The 6 with none are listed in the evidence file. The 3 reference tasks have no markers.

## Demo commands and run times (this machine)

| command | time |
|---|---|
| `repoforge instance list` | 1.2 s |
| `repoforge export pairs --out dist/pairs/` | 4 s |
| `repoforge score --task max-uses --junit <report>` | 0.7 s |
| `repoforge score --task max-uses --patch contracts/research-ir/max-uses/wrong/m4-drop-validate-tag-min.diff` | 54 s (Docker); reward 0.6, as recorded |
| `repoforge instance new --task envvar-first --seed 101` | 6 min (`max-uses`: 9 min; one run took 24 min while short of memory and competing with a duplicate) |

## Checks

- Offline suite (`-m "not docker and not network"`, per test folder), run twice: **1,029 passed, 0 failed, 5 skipped, 29 deselected**, both times.
- `git diff v1.7.1-submission -- tasks contracts evidence lean` is empty: no shipped package, spec, evidence or manifest changed.
- Secret scan: see `evidence/C-secret-scan.txt`.

## What went wrong during the run

- The first background job was reported as stopped for low memory, but its processes kept running. Its first instance crashed when `docker ps` failed; it moved on to the next. A second run of the first instance was then started beside it for a few minutes, against the one-job rule. Both were sorted out and all four instances were built by a single run each (EX-D12, `PROGRESS.md`).
- Docker Desktop was restarted between instances on the user's instruction, only while no container was running.
- An early commit (`0ba5ff5a`) holds this machine's home path in four Lean manifests. The code was fixed and the manifests regenerated, but **the branch history still contains it: do not publish this branch's history.**

## Limitations

- Instances keep the parent's rule structure by design: they test memorised names and values, not new reasoning. No agent was run on them.
- Only two parents; `trim-value-min-size-value-regex` has none (EX-B1). `envvar-first` keeps its keyword (EX-D6).
- Names are two-word compounds and a re-chosen message can fit its context less well.
- A rejected pair is wrong under these tests only; `alternative_correct` was not reviewed by a person.
- Rule markers do not cover seeded differential rows, so profiles undercount which rule a differential failure belongs to.

## Suggested lines for `PITCH_NUMBERS.md` (not applied)

1. "4 fresh instances compiled from 2 shipped specs with new names or limits: same rule graph, Lean-certified (65/65, 67/67), byte-identical on rebuild, nop 0.0, oracle 1.0, every wrong solution below 1.0; no model." (`docs/research/extras/evidence/A-instances.md`)
2. "Training data as a by-product: 60 verified chosen/rejected pairs from the shipped tasks and 30 scored agent patches." (`docs/research/extras/evidence/B-pairs-and-scores.md`)
3. "A per-rule score card says which rule or boundary a patch missed; 45 of 51 wrong solutions fail a test on the rule they target." (`docs/research/extras/evidence/B-pairs-and-scores.md`)
