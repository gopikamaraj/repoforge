# Stage 9 — determinism and replay

`scripts/research/world_replay_check.py` hashes every world-engine output, rebuilds all of them with `scripts/research/world_replay_all.py` (no model, no network), and compares bytes.

**The rebuild:**
- Stage 2 (replay);
- Stage 3 (replay of all 295 sections and the merges);
- the four fits with the model's logged domain answers and verdicts;
- the gap rankings with logged scenarios;
- the classifier;
- the Stage 7 mapping;
- the Stage 8 matching and recall;
- the free-text filter summary and the Stage 8 proxy.

**No model:** replay mode never builds the model client, and the decision log answers every question. The model URL was unset, so the loader had none.

**No network:** fetches come from `world/fetch-log.json` and the cache. `GIT_NO_LAZY_FETCH=1`, and HTTP proxies point at a closed port.

**Result, 36 files:**
- the inventory, its report, the cache index and the fetch log;
- the graph and extraction files;
- the studies, fits and gaps of four targets;
- the review files;
- the mappings, the realism results, the proxy and the blind choice.

**36 of 36 byte-identical; 0 differ. Model calls 536 before and 536 after** (`09-replay-check.json`).

**The first check** (`09-replay-check-first.json`) found 2 files different: `realism-proxy.json` and `review/summary.json`. Both had last been written in the model-free period, before the live fits, so that rebuild was the first to regenerate them from the new inputs. The second check compares a fresh rebuild with a fresh rebuild: 36 of 36.

**Counted tasks rebuilt twice:** none exist (Stage 7 made no task).
