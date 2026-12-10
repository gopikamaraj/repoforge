# v2.0 preview — blockers

- **B1 — v1.9 did not deliver the zod and jsoncpp surfaces or a jsoncpp fit** (v1.9 B7). The prompt lists "tree-sitter
  surfaces for zod and jsoncpp, the jsoncpp fit" as existing. They do not exist. Re-fits of jsoncpp (Stage 1 step 8, Stage
  3.2, Stage 3.6) need a jsoncpp repository model first; until then only click and zod are re-fitted, and jsoncpp is
  recorded as not fitted.
- **B2 — The v1.9 VM preview does not exist** (v1.9 B6: Stage 9 skipped by the owner). Stage 5 here needs the owner anyway
  (settings on the VM, Vertex IAM role, deploy).
- **B3 — Frontier models need the owner.** Every anthropic, gemini or vertex call is paid or billed to credits; the rules
  say to ask before paid calls. Until the owner says yes, frontier parts are built and tested with mocked HTTP and
  recorded as not run.
- **B4 — The core operations were not physically moved into plug-ins** (V20-D14): catalogue version 1 holds the
  three extension packages byte for byte and lists the core operations by hash. A physical move rewrites the IR.
- **B5 — Stage 1c check 6 (factory proof) is not wired.** The chooser menus and the IR do not yet load a catalogue
  plug-in; a draft that passes checks 1-5 is recorded as stopped at the factory proof and is never adopted.
- **B6 — Stage 5 (the VM preview) needs the owner.** Installing on the VM, its settings, outbound network, a cron
  and the landing page are external infrastructure changes, and the prompt says "ask me" before any VM setting; the
  owner also skipped v1.9's VM deploy (B2), so there is no v1.9 preview service to replace. Nothing was changed on
  the VM. Ready for the owner, in order:
  1. Vertex for the VM's service account (the owner runs it; placeholders, not values):
     `gcloud projects add-iam-policy-binding <PROJECT_ID> --member="serviceAccount:<VM_SERVICE_ACCOUNT_EMAIL>" --role="roles/aiplatform.user"`
  2. On the VM, the settings file named by `REPOFORGE_ENV_FILE` (the owner writes it): `REPOFORGE_VERTEX_PROJECT`,
     `REPOFORGE_VERTEX_REGION` (default `global`), `REPOFORGE_VERTEX_MODEL`; `REPOFORGE_ALLOW_PAID=1` and
     `REPOFORGE_HOUSE_PROVIDER=vertex` only if the 2 free frontier runs a day should be offered; `REPOFORGE_PUBLIC=1`.
  3. Install `preview/v2.0` (tag `v2.0-preview`) on the preview service only; check `/vm/` still shows the submitted
     release's commit.
  4. Daily cron for the cache (built and tested here: `repoforge world prune-cache`, a dry run unless `--apply`; it
     never prunes a file any world version references, and keeps `http/` because replays read it):
     `17 3 * * * cd <checkout> && .venv/bin/repoforge world prune-cache --days 30 --apply >> runs/prune.log 2>&1`
  5. `/start/`: rename the v1.9 preview section "RepoForge preview", add a "World engine" link (`#/world`) under it,
     keep "Submitted release (v1.8.5)" as it is, no dates or timing claims.
  6. Live checks through the public URL (Stage 5.5); the same checks already pass locally on a scratch world
     (`scripts/v20/ui_e2e.py`, 34/34), with the visitor-key path tested on fake keys only.
- **B7 — Discovery cannot tell a library from an application.** s33-peers kept `sharkdp/bat`, `sharkdp/fd` and an
  unrelated AI-skill repository on README similarity and stars; s32-json-c kept `redisson/redisson` and a dataset.
  They added no capabilities (nothing verified), so no fit changed, but they show up as libraries. A fix needs a
  versioned discovery v3 (for example a dependency-install or import signal in the README, or the registry kind);
  not built.
- **B8 — The draft contract and the safety lint disagree about the binding file.** The contract says
  `binding_click_py` is "text; it is not executed"; the safety lint parses `bindings/click.py` as Python. 6 of the 15
  counted draft attempts stopped there. Fix (not applied, so the counted runs stand as measured): say in the
  contract that the binding is Python source with comments allowed, under a new contract version.
  - **Status (V20-D30): fixed** under `retry_v` 4 at your request; re-measured as `s35-b8-1..3` (see PROGRESS).
- **B9 — Full validation needs a research test image that nothing builds (follow-up, 10 Dec).** Full builds of a
  page-made spec run their sanity and wrong-solution tests in `research-click-env:8.5.1`, which was built by hand in
  phase 0 and is not made by any deploy step; on the VM it is a manual tag (V20-D39). Follow-ups, not done:
  - full validation should build `research-click-env` itself when it is missing, so a fresh deploy needs no manual
    step;
  - rename the research image, or rebuild it from the current recipe in code, so the name no longer points at an
    outdated recipe (phase 0's Dockerfile, sha256 `ba162a23…`, against today's `93e59399…`).
