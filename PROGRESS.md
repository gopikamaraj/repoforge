
### 9 Dec 2026 — third preview snapshot, live check 3
- Public `preview` d67c5815 (fast-forward from f7186ebc; full-tree scans: identity 0, secret 67 = the 64 in files
  identical to public `main` + the 3 lines of `test_ui_product.py` that are identical to `main`). Deployed on the VM;
  landing page regenerated.
- `docs/post-submission/live-check-3.json` (`--no-run`): 90 of 91. The one failure is Research › Limits and next on
  the submitted site (its research branches are not in a public clone; the release is frozen). On the preview: the
  page loads, Results shows Phase 5 (6 targets) and Wave 1 (8), and the 5 branch-sourced metrics have values.
- VM settings file written with the owner's yes (`OLLAMA_BASE_URL`, `REPOFORGE_OLLAMA_MODEL` only); the preview's
  local model probe: live, 18 models.

### 10 Dec 2026 — model-backed experiments on the VM preview (gemma4:31b via the VM settings file)
All four from the preview's Versions page (Playwright), domain command-line-parsing, base 15; ACTIVE stayed 15 in each;
0 console errors.
- `ui-x-20261210T064721Z` (discovery + local, 146 s): 1 model call (peer suggestions, ok). GitHub refused requests
  (403, its search limiting); the new warning showed under step 2 on the live page. 101 found, 0 kept: nothing to
  extract.
- `ui-x-20261210T065132Z` (peers google/python-fire, 10 s): no model call. The model is used only when the `local`
  input is ticked; the form's model-source selector alone does not turn it on.
- `ui-x-20261210T065213Z` (peers + local, 70 s): extraction kept 11 (6 second-check supported); then the model
  server did not answer one merge call (9 recorded calls ok) and the run stopped with MODEL_ENDPOINT_UNAVAILABLE.
  Probed 3 times right after: live.
- `ui-x-20261210T065445Z` (the same again, 86 s): all 10 steps; extraction kept 11 (5 supported, 2 dropped
  QUOTE_NOT_FOUND), merge 2 groups + 7 singles, review 5 new and 4 queued. Not adopted.

### 10 Dec 2026 — correction C2, snapshot c66ac30a, tag preview-20261210, live check 4
- C2 (world version 16): `verified_by` of the two s36-d capabilities now names the Claude Code session. Replay
  correction-C2: 139 files identical; correction-C1 still identical. V20-D34: human input records who typed it.
- Unit suite: 929 passed, 3 skipped (2 need an idle Docker; 1 waited for version 16 to be committed and then
  passed, 7 of 7 in `test_v20_versions.py`).
- Public `preview` c66ac30a (from 054903f1; the 20 changed files: identity 0, secret 0); new tag `preview-20261210`.
  The VM preview runs it with its 5 live audit lines merged back in time order (backup in the VM's backup folder).
- `docs/post-submission/live-check-4.json` (`--no-run`): 88 of 91. Two are github.com answering 429 to the checking
  machine (both files exist; 200 a minute later); one is Research › Limits and next on the frozen submitted site.
