# Final merge: decisions (FM-D*)

Choices the final-merge prompt does not cover, each taken conservatively, with the reason.

## FM-D1. Where the final merge's evidence goes
The prompt names both `evidence/final/` (Stages 0, 2, 4) and `docs/release/evidence/final/` (Rules: "Real output goes in docs/release/evidence/final/"). **All final-merge evidence goes in `docs/release/evidence/final/`.** Reason: the rule is the general statement; the release kept its own run logs under `docs/release/evidence/` and reserved top-level `evidence/` for the shipped per-task validation records (`VALIDATION_SUMMARY.md`, `validation/`, `lean/`), which this step updates in place where the prompt says so (`evidence/lean/summary.json`).

## FM-D2. The secret-echo policy, and how the Path task's choice was re-made
- **Which names are secret-named:** a parameter name with a word (split on `_`, `-` and case changes) that is one of `token`, `password`, `passwd`, `secret`, `key`, `credential`, `auth` or a plural of one, or that is `api_key` / `apikey`. Whole words only, so `keyword`, `monkey` and `author` are not secret-named. `src/repoforge/ir/policy.py`.
- **What may not render the value:** a `format_error` routed from a secret-named parameter's op may not use a field that renders the value (`raw.repr`, `raw.str`, `value.str`, `value.compact`), and no `help_fragment` may show a secret-named parameter's default.
- **The template filter:** a value-echoing template is **replaced in place by a redacted variant** (`no-match` → `no-match-redacted`: "the value does not match the required pattern."), not just dropped. Reason: the `pattern` rule's two templates both echo the value, so dropping them would leave the slot empty. The filter changes nothing for an ordinary name, so every decision log recorded before it still replays byte for byte.
- **The re-made choice:** the Path task's log was replayed against the lists code produces now. Only `template2` changed (`[no-match, bad-format]` → `[no-match-redacted, bad-format-redacted]`), and the recorded answer `no-match` (model) is gone, so the heuristic ranker re-made that one choice: `no-match-redacted` (0 model calls). Every other answer is the model's original one.
- **Where the new log goes:** next to the old one, in the same run folder (`01-trim-value-min-size-value-regex.policy-fix.decisions.json`; the original log is kept unchanged). The spec keeps its run and attempt, so replay sees the same keyword set (SG2-D18), and its header names the new log and the fix. Conservative because it adds a file and edits no recorded evidence.

## FM-D3. A test's callback output is observation, not an echo
The generated tests' fixture command prints each parsed value (`token='alpha'`), which is how every generated test observes what the library parsed. The scan reports these lines but does not count them as echoes: they are not the feature's error messages, help text or instruction example output, which is what the policy covers. Changing that observation would change every generated test's design, which the prompt does not ask for. Reported per task in `docs/release/evidence/final/02-secret-echo-scan.md`.

## FM-D4. A hand-written IR spec counts as the input, not as a produced artefact
The tier rule lists "spec choices" among the artefacts that must come from code. The 8 hand-specced tasks have a spec a person wrote (in a Claude Code session); every artefact produced from it (tests, instruction, reference, wrong patches) comes from code or search. They are labelled **deterministic**: the rule's concern is what a model chose, and the spec is the requirement being compiled, not a model choice. The alternative (calling them hybrid) would leave no deterministic task at all, which misdescribes how they were made. Stated in `tasks/SUBMISSION_SET.md` under the rule.

## FM-D5. The old `tier` label becomes `origin`
`tasks/set.json` and `tasks/MANIFEST.json` already had a `tier` field holding how a task was first made ("spec-compiled (hand-specced)", "Phase 5 (advisor)", …). The prompt asks for `tier` to hold the computed tier. The old label is kept, renamed `origin`, so no information is lost; `scripts/release/submission_set.py` and `manifest.py` write both. No code in `src/` reads either field (checked with `git grep`).

## FM-D6. Container names
The prompt asks for containers prefixed `release-final-`. Harbor and `repoforge task build` name their own containers and images, and changing that would change the validated code path. Instead, this run's temporary folders are prefixed `release-final-` where this run's own scripts create them (`rebuild_compare.py`), `docker ps` was checked empty before every Docker job, and only one Docker job ran at a time.

## FM-D7. The clean-machine test runs offline
**The conflict:** Stage 6.1 asks to "install from the README, and run the quickstart exactly as written". The README's install clones click from GitHub and runs `pip install` against PyPI. The final-merge rules say "No web access". The promotion run also read cloning as web access (PR-D7), so the rule wins here too.

**What `scripts/release/clean_machine_offline.sh` does instead:**
- **Clone:** clones `release/submission` from the local repository into an empty temporary folder (prefix `release-final-clean-`), exactly as the release's `clean_machine.sh` did.
- **Click:** clones click from the local full clone (`workspace/click-full`, the same upstream history) instead of GitHub, then checks out the pin exactly as the README says.
- **Code:** runs the **clone's** code. `PYTHONPATH` points at the clone's `src`, and a step checks that `repoforge` is imported from the clone. The dependencies come from this worktree's `.venv`.
- **Commands:** runs the README's 5-minute check and quickstart commands word for word, with Lean off and no model settings.
- **Clean-up:** deletes the temporary folder at the end.

**What this does not test:** `pip install -e ".[dev]"` and the dependency list in `pyproject.toml`. That part stays UNVERIFIED on v1.1. The last full clean-machine run with install is v1.0's run 4, on `a7d83fe`, which passed. `pyproject.toml` has not changed since v1.0 (`git diff acc4fdc -- pyproject.toml` is empty), and every third-party module the merged code imports (pydantic, typer, pyyaml, hypothesis) is already declared there.

## FM-D8. The account name inside pytest's temporary folder is redacted too
After the prefix redaction, two evidence files still showed the owner's account name in pytest's temporary folder name: `<HOME>/AppData/Local/Temp/pytest-of-<name>/…`. The prompt names only the home-directory prefix. Leaving the name in a path would defeat the redaction, so these 89 occurrences became `pytest-of-<USER>`, with the same script and the same disclosure. Other mentions of the owner's first name in prose (for example "RepoForge is Gopi's entry") are authorship, not paths, and were left alone. Container logs' `pytest-of-root` is not personal and was left alone.
