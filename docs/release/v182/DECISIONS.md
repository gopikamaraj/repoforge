# v1.8.2: decisions

- **V182-D1. Part E (owner):** set B from `research/factory-set` (18a7c545) is copied, never merged, to
  `examples/factory-set/` and shown, not counted. Set A, `tasks/MANIFEST.json`, `contracts/` and `evidence/` are as in
  v1.8.1.
- **V182-D2. One implementation.** `--no-model` is the set-B profile's deterministic chooser; v1.8.1's
  `intent/heuristic.py` is removed and its two local runs can only be replayed with v1.8.1. The strength gate stays one
  module (`intent/strength.py`): the intent flow flags, the chooser profile rejects.
- **V182-D3. Release wording kept.** Where v1.8.1 and the research branch worded the strip and lower rules
  differently, v1.8.1's wording stays, so set A cannot change. Set B therefore cannot be replayed from this tree.
- **V182-D4. Generator fixes gated.** The two fixes set B needed apply only to specs marked `world-gap`; without the
  gate, 5 committed intent-run specs rendered differently. With it, all 319 committed specs render as before.
- **V182-D5. Index files.** `set.json`, `MANIFEST.json` and `SUBMISSION_SET_B.md` of set B are rewritten by
  `scripts/factory_set/import_set_b.py` (new folder, `counted: false`, a note); every package, contract and evidence
  file is byte for byte the research branch's. Set B has no raw Harbor archive in the copy to withhold.
