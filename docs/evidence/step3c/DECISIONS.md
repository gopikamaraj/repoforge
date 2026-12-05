# Step 3c: decisions taken without the owner

Each entry gives the decision and why it is the most conservative choice.

1. **I created the worktree.** `../repoforge-localflow` did not exist when the session started (`git worktree list` showed only `repo-forge`, `repoforge-overnight`, `repoforge-research` and `repoforge-research-p1`).
   - I ran `git worktree add ../repoforge-localflow -b step3c-localflow-tuning step3b-local-flow`. This is exactly the layout the brief describes. It touches no other worktree and deletes or pushes nothing.
2. **The worktree got its own environment.** These files are git-ignored, so they are not in a new worktree:
   - **venv:** a new `.venv` (uv, Python 3.12) with an editable install of this worktree. The main worktree's venv points at the main worktree's `src`, so using it would run the wrong code.
   - **`.env`:** copied from `../repo-forge/.env` with `cp`. Its values were never printed.
   - **click clone:** `workspace/click` was copied from `../repo-forge/workspace/click`, including its upstream refs, which the novelty check needs. The other clone is never written to.
   - **data:** `repoforge-data/` is created fresh by the tools.
3. **The same existing contracts as the counted run.** The counted run's own accepted task (`format-help-list`) now exists under `contracts/click/generated/`. Re-running the same cells against it would make a04's idea a duplicate.
   - The measurement uses `--contracts workspace/measure-contracts`: the 5 Step 2 contracts and the 3 generated contracts that existed when the counted run started, without `format-help-list`.
   - New contracts are written to `workspace/measure-contracts/generated/`, which is git-ignored. Accepted ones are copied into `contracts/click/generated-step3c/` for the record.
   - This keeps the before and after comparison on the same cells with the same context.
4. **Docker etiquette.** A container I did not start (`research-click-env:8.5.1`, the research session) was running before my first Docker job, so I wait as the brief says (poll every 2 min, at most 60 min). The wait is recorded in PROGRESS.
5. **Failover model as in the counted run.** The measurement runs with `REPOFORGE_OLLAMA_MODEL2=gemma4:31b` in its environment, the same failover the counted run used for 46 of its 709 calls. The primary server had another client's `gpt-oss:20b` and `qwen3-vl` loaded at the start. `.env` is not edited.
6. **The D model stays `gemma4:26b`** (Stage 3.4 side test, `d-side-test.md`).
7. **Model mix in the measurement.** From a02 onward, the primary server held another client's models (`gpt-oss:20b`, `qwen3-vl`), so calls failed over to the secondary (`gemma4:31b`). The counted run had the same failover, but used it far less (46 of 709 calls).
   - I did not force the primary. That would evict other users' models from a shared GPU that others need today.
   - The results report calls per server and model, and treat the model mix as a confound.
8. **Stage 5 time box (3.5 h, 12:41-16:11 UTC).** If the 15-attempt run is still going at about 16:15 UTC:
   - I stop it after logging, then unload our models;
   - I compare before and after on the attempts it completed, against the same attempts of the counted run.

   The ablation runs only if time remains.
9. **Model-load time is a shared-GPU confound, not a stop condition.** At 15:30 UTC the measurement had spent 1260 s loading models, against 60.5 s in the whole counted run.
   - The per-request `num_ctx` is off in this run (`code_num_ctx` is None), so our requests do not force reloads.
   - The loads come from other clients' models sharing the GPUs. At 15:35 UTC the secondary held another client's `qwen2.5:14b`, and our `gemma4:31b` reloaded on 21 of its 21 D-body calls. The primary's `/api/ps` was not readable.
   - Both servers kept answering, so the brief's stop rule (both unreachable or evicting for more than 30 minutes) does not apply. The run continues.
   - The results report load seconds per server and step, and do not credit or blame `keep_alive` for them.
10. **The measurement stopped at the time box; there is no ablation.**
    - At 16:15 UTC the run had finished a01-a11. I stopped it (PIDs 30432, 26640, 29832) during a12, whose partial calls stay in the run directory but are left out of every table. The run's own `finally` unload did not run, so I unloaded with `repoforge config unload` (`unload-after-measure.txt`). Our model was loaded only on the primary; the secondary held another client's model.
    - The before/after compares a01-a11 of both runs (`scripts/step3c_compare.py ...@11`), and also lists the counted run's full 15.
    - The ablation (`--tuning cases`) would need another ~2.5 h. That does not fit before Stage 6's 45-minute reserve, so it was not run. The results say so instead of guessing what it would show.
    - The code on the branch is the measured code. Fixes the results point to are listed as next steps, not made after the measurement.
