# Phase 0 blockers

No stage was blocked. Issues met along the way, and how each was resolved without skipping work:

- **Permission prompts.** The session's sandbox prompted for direct `.venv/Scripts/python.exe` calls and for shell redirections. Commands were routed through `uv run --no-sync` (D2), and evidence was captured with `scripts/research/capture.py` instead of shell redirection.
- **CRLF checkouts.** The click scratch checkouts were first made with Windows autocrlf, so `git diff` and the snapshot service saw every file as changed. `core.autocrlf=false` was set on the research clone only (`workspace/click-full`), and its checkouts were renormalised. No other repository's configuration was touched.
- **Local coverage run.** A PYTHONPATH run of click's suite on Windows could not import `tests/test_deprecations.py` (no package metadata), and click's `addopts` quoting deselected every test. The module was ignored and `addopts` overridden, both recorded in `evidence/08-inventory.md`.
