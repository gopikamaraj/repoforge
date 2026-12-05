# Test Results — M0

Every result below was produced by running the command shown. Nothing is projected or summarised from expectation.

**Environment:** Linux workspace, Python 3.13.18, Git 2.43.0, pydantic 2.13.5, Typer 0.29.2, run on 2026-11-23.
The project targets Python ≥ 3.12; 3.12 itself has not been run yet (see KNOWN_LIMITATIONS).
**No Docker daemon was available**, so image-digest resolution was tested against a stand-in `docker` executable.

## 1. Automated test suite

```
$ python -m pytest -q
116 passed, 1 skipped in 7.44s

$ REPOFORGE_NETWORK_TESTS=1 python -m pytest -q tests/integration/test_real_repository.py
1 passed in 12.33s
```

| File | Tests | Covers |
|---|---|---|
| `tests/unit/test_core.py` | 21 | Path validation (tab, newline, backslash, `..`, absolute paths, non-UTF-8), byte ordering, canonical JSON, symlink-relative resolution, credential redaction |
| `tests/unit/test_tree_hash.py` | 12 | Same hash across clones, locations and runs; content and executable-bit changes alter the hash; commit metadata does not; cache exclusion is recorded; `build/`, `dist/` and `generated/` are not excluded; virtualenv detection via `pyvenv.cfg`; manifest layout; committed content used rather than the working tree; custom policies and version clashes; pinning older commits |
| `tests/unit/test_environment.py` | 31 | Manifest classification; LOCKED, PINNED, UNLOCKED, CUSTOM and NOT_DETECTED; Python-version source priority; malformed `pyproject.toml`; Django detection; no false framework matches; ambiguous frameworks; Docker digest resolution for registry, local-ID, pinned-mismatch, missing-image, daemon-down and no-CLI cases |
| `tests/security/test_snapshot_policy.py` | 34 | Dirty trees: modified, staged, untracked and deleted files rejected, ignored files allowed. Submodules (gitlink, `.gitmodules`) and LFS (attributes, pointer file) rejected. Eight unsafe-symlink patterns rejected, each for its stated reason. Safe file and directory links accepted. Bad repository input and option injection rejected. Data directory inside the repo. Credentials never persisted. Tamper detection on `files.json`, identity fields and extra files. Read-only store. Snapshot-ID path traversal |
| `tests/integration/test_cli.py` | 10 | The installed CLI run as a subprocess: snapshot-then-inspect round trip; **independent hash recomputation with no RepoForge imports**; reuse; command-sensitive identity; `--verify-source` from a fresh clone; commit pinning; stable exit codes; tamper → exit 4; layered digest test; the relative-path milestone command |
| `tests/integration/test_snapshot_identity.py` | 8 | Remote URL normalisation (6 spellings). Shallow and full clones give the same snapshot ID. HTTPS and SSH remotes give the same IDs, using separate stores so reuse cannot mask a difference |
| `tests/integration/test_real_repository.py` | 1 (opt-in) | Django Oscar 4.2.1: shallow and full clones agree; integrity OK; every source re-derivation check passes |

### Failures found and fixed during the session
1. **Fixture bug.** `test_gitlink_submodule_is_rejected` failed: adding a gitlink with `update-index` left no directory, so Git reported a deletion and the dirty check fired first. The fixture now creates the empty directory a non-recursive clone would leave, and asserts the status is clean.
2. **Weak test.** One symlink case claimed to test lexical-normalisation escapes but failed on its first, unrelated link. It was replaced with a case where the first link is safe (`here -> .`) and only realpath-style resolution catches the escape. Every symlink case now asserts its failure reason.
3. **Real defect (ADR-006).** Shallow and full clones of Django Oscar 4.2.1 produced different snapshot IDs for the same commit. Fixed, with regression tests.
4. **Environment effect (ADR-006).** `git remote get-url` returned an operator-rewritten URL. RepoForge now reads the configured value.
5. **Integrity gap (ADR-007).** Non-identity fields of `snapshot.json` could be edited undetected. A record digest and full source re-derivation were added, with a test showing what each layer catches.

## 2. Milestone commands against real Git repositories

The full transcript is in `docs/evidence/m0-cli-session.txt`. Key results:

| Repository | Snapshot | Commit | Files | Source-tree hash | Environment |
|---|---|---|---|---|---|
| `./sample-project` (synthetic calculator) | `snap_4fb4167b8cafb52c3f31` | `b26de759…` | 5 | `eea33a3a…99a3` | Python, PINNED |
| [django-oscar](https://github.com/django-oscar/django-oscar) tag 4.2.1, shallow | `snap_bea65b1a13457bc77a68` | `d0a70850abf8e4229d4971aa7e8f4643326ec9f3` | 1,582 (55.8 MB) | `e4bc39ac…21c2` | Django, UNLOCKED (`requirements_migrations.txt` unpinned) |
| [pallets/click](https://github.com/pallets/click) main, shallow | `snap_b4e2951ce2da5ad9c035` | `08b803cf…` | 179 | `f9e568fe…de80` | Python, LOCKED (`uv.lock`) |

- **Dirty tree:** `repoforge repo snapshot --path ./sample-project` after editing `calculator.py` fails with `DIRTY_WORKING_TREE`, exit 3, listing ` M calculator.py`.
- **Inspect:** `repoforge repo inspect <id> --files` shows all 11 integrity checks `ok`, exit 0.
- **Timing:** the Oscar snapshot took 0.58 s wall-clock.

## 3. Independent verification of the Django Oscar snapshot

The same source-tree hash was obtained in three independent ways:

```
# (a) RepoForge, from the shallow clone
source_tree_hash  sha256:e4bc39acce55f04398ac10c8be7b36b54679c45f8fc3e897971680fb443b21c2

# (b) RepoForge re-derivation from a separate FULL clone (different object store)
$ repoforge repo inspect snap_bea65b1a13457bc77a68 --verify-source ./oscar-full
    [ok] source:source-tree-hash
    [ok] source:git-tree
    [ok] source:file-index
    [ok] source:environment
    [ok] source:summary-fields
[exit 0]

# (c) git + coreutils only, no RepoForge code
$ { printf 'repoforge-source-tree-manifest/1\npolicy-version\trepoforge-tree-v1\npolicy-sha256\t%s\n' "$POL"
    git ls-tree -r -l --full-tree $C | LC_ALL=C sort -t$'\t' -k2,2 | while IFS=$'\t' read meta path; do
      set -- $meta; printf '%s\t%s\t%s\t%s\n' "$path" "$1" "$4" "$(git cat-file blob $3 | sha256sum | cut -d' ' -f1)"
    done; } | sha256sum
e4bc39acce55f04398ac10c8be7b36b54679c45f8fc3e897971680fb443b21c2  -

$ sha256sum -c snapshot.json.sha256
snapshot.json: OK
```

Shallow and full clones of tag 4.2.1 now produce the same snapshot ID, and the second call reports `reused: true`.

## 4. Not yet tested (M0 list; see the M1 section below for M1)
- A real Docker daemon. Digest resolution was tested with a stand-in executable only.
- Python 3.12. Only 3.13.18 was available here.
- macOS and Windows hosts.
- Repositories larger than Oscar (~56 MB of blobs).

---
# M1 results (2026-11-23)

All numbers below come from commands executed in this workspace. Raw output: `docs/evidence/m1-pytest-full.txt` and `docs/evidence/m1-calculator-lifecycle.txt`.

## 1. Test suite
`python3 -m pytest tests` on Python 3.13.18 with a real Docker daemon (29.10.0) and the local image `repoforge-local/py:host` (image ID `sha256:f79d03f4613c…`):

**229 passed, 1 skipped (network clone test, opt-in), 1 xfailed (KL-1, expected), 123.7 s** (231 collected).

| Area | Tests | Notes |
|---|---|---|
| M0 (unchanged) | 117 | 116 pass, 1 network test skipped |
| JUnit parser | 20 | missing/empty/malformed/DOCTYPE/oversized/duplicate/collection error/xfail |
| Verdict precedence | 14 | includes an exhaustive 6³ check: PASS only if every mandatory gate passes |
| Gates | 20 | known/new/unclassified, skipped, deleted test, flaky, timeout, OOM, infra |
| Workspace + evidence + exit-code consistency | 34 | patch escape, symlink add, protected globs, tamper, unlisted file, no overwrite |
| Real-container tests | 25 | below |
| Known limitation | 1 xfail | KL-1 |

## 2. Real-container tests (every one ran a container)
Lifecycle (Master §11, 11 steps) · task accepted for a good bundle · task **rejected** when a weak bundle accepts the wrong implementation · task rejected when tests pass at start · patch edits a protected test → BLOCKED · adds a new test file → BLOCKED · adds `conftest.py` / `pytest.ini` → BLOCKED · patch does not apply → FAIL · infinite loop → FAIL (RESOURCE_TIMEOUT, both attempts) · 2 GB allocation at a 128 MB limit → FAIL (RESOURCE_OOM, exit 137) · `os._exit(0)` before the report → UNVERIFIED (INVALID_RESULT) · syntax error → build gate FAIL, later gates skipped non-mandatory · pre-existing failing test is KNOWN_FAILURE and not penalised, while a patch that breaks `add` gives NEW_FAILURE · attempt-dependent test → FLAKY · missing image → BLOCKED · tampered `snapshot.json` → BLOCKED/INTEGRITY · unrelated repository → BLOCKED · tampered evidence refuses replay · changed image ID → NON_COMPARABLE · behaviour differs on replay → MISMATCH (engine wrapped to inject the difference) · unusable baseline is not cached.
Sandbox probes from inside a container: no network (connect fails), uid 65534, `CapEff` all zero, read-only root, no Docker socket, `/root` unreadable, fork bomb stopped by the PID limit.

## 3. Calculator lifecycle through the CLI
`bash scripts/calculator_lifecycle.sh` (transcript in `docs/evidence/m1-calculator-lifecycle.txt`):

| Step | Command | Result |
|---|---|---|
| 1-3 | `repo snapshot --image …`, `verify baseline` | PASS, 2 tests, snapshot digest recorded |
| 4 | `verify run` (no patch) | **FAIL**, exit 1; G2 failure class MISSING_API; G3 PASS |
| 5-7 | `verify run --patch reference.diff` | **PASS**, exit 0; 3 feature tests; regression clean vs baseline |
| 8-9 | `verify run --patch incorrect.diff` | **FAIL**, exit 1; failure class ASSERTION |
| 10-11 | `verify task … --incorrect …` | **ACCEPTED**; start FAIL, reference PASS, incorrect FAIL, replay REPRODUCED |
| – | `verify show <run>` | all evidence hashes verified (15 checks, 0 failed) |
Wall time: about 1.7 s per baseline, 3 s per change verification (two attempts per gate).

## 4. Defects found by testing and fixed
1. **Bad baseline cached forever.** A baseline that timed out was recorded as *the* baseline for its key (first-write-wins), so later changes could never get a proper one. Found while reviewing my own code; now cached only if usable. Test added.
2. **Test fixtures, not engine bugs:** a hand-written patch was malformed, and one regression test forgot that deleting a passing test is itself a regression. Patches are now generated with `difflib`.
3. **A wrong assumption about the image** (`/root` exists) was corrected in a probe test.

## 5. Found and not fixed
**KL-1: a hostile patch can forge the report and get a wrong implementation through G2.** Demonstrated with a real container (strict xfail test). In that run G3 caught it by luck. See `KNOWN_LIMITATIONS.md`.

## 6. Not tested
Real registry image digests · `python:3.12-slim` and the Dockerfile · Python 3.12 · rootless Docker · macOS/Windows · any real repository's test suite (Oscar, click) · G4/G5 (not built) · repeats above 2.
