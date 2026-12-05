# Step 2 preflight: offline suite on Windows (triage of 01-offline-pytest.txt)

Result: **9 failed, 195 passed, 27 skipped** (48 s).
- **27 skipped:** 25 Docker engine tests and 1 known-limitation test skip because M1's local image `repoforge-local/py:host` is not built on this machine. 1 network test is skipped by design.
- **9 failed:** this is the first time the suite has run on Windows; M0 and M1 were tested on Linux only (KNOWN_LIMITATIONS: "Linux only"). The error lines below come from the log.

| # | Test | Error | Cause | Kind |
|---|---|---|---|---|
| 1 | `security/test_snapshot_policy.py::test_path_with_tab_is_rejected` | `OSError: [Errno 22] Invalid argument: …bad\tname.py` | NTFS cannot create a file name containing a tab, so the fixture fails before RepoForge code runs | Test fixture cannot run on Windows |
| 2–6 | `unit/test_environment.py` (5 tests: registry digest, local image id, pinned digest, missing image, daemon down) | `OSError: [WinError 193] %1 is not a valid Win32 application` | The tests replace `docker` with a fake shell script, which Windows cannot execute | Test fixture cannot run on Windows |
| 7 | `unit/test_tree_hash.py::test_executable_bit_changes_hash` | The hash is unchanged after `chmod +x` | NTFS has no exec bit and Git for Windows uses `core.fileMode=false`, so the fixture's commit never records mode 100755 | Test fixture cannot run on Windows |
| 8 | `unit/test_tree_hash.py::test_manifest_layout_and_byte_order` | Expected `B.py`, `a/z.py`, `b.py`, `é.py`; got 3 entries without `B.py` | `B.py` and `b.py` collide on the case-insensitive filesystem, so one file is lost when the fixture creates them | Fixture cannot run on Windows. **It also confirms the existing limitation** "case-only path collisions are not flagged". |
| 9 | `unit/test_workspace_and_evidence.py::test_patch_adding_a_symlink_is_detected` | `new_symlinks == ()` for a patch that adds a symlink | Git for Windows defaults to `core.symlinks=false` and applies the link as a plain file, so G6 sees no symlink | **A real product gap on Windows hosts:** M1's protected-change check (G6, symlink rule) does not work there |

## Effect on Step 1 and Step 2
- **Step 1:** none. Harbor validation ran in Linux containers and does not use these code paths.
- **Step 2:** the new factory validates through `harbor run` (Linux containers), not M1's local sandbox. Failure 9 matters only if the factory reuses M1's `apply_patch` on the Windows host.

## Resolution (Gopi chose "fix for Windows first")
- **Failures 1–8 (setup):** the fixtures were made portable (ADR-023). Commits that NTFS cannot hold are built from git objects; the exec bit is set with `git update-index --chmod=+x`; the fake `docker` is a Python stand-in launched by `docker.bat`.
- **Failure 9 (symlink, a product gap):** fixed in `verification/workspace.py`. A path counts as a symlink if `git apply --summary` or the disk says so. Two new tests force `core.symlinks=false` on every OS.
- **M1's test image** `docker/test-runner.Dockerfile`, never built before, was pinned by digest and built, so the 26 Docker tests ran on Windows. They found 3 more failures:
  - two were a **real bug on every OS**: the patch was hashed as normalised text but stored with Windows CRLF. Fixed by handling the patch as exact bytes, with explicit UTF-8 everywhere;
  - one was a **transient Windows rename lock** when publishing evidence. Fixed by a bounded retry in `core/fs.publish_dir`, which never overwrites.
- **Result:**
  - offline suite: `02-offline-pytest-after-windows-fixes.txt`, 206 passed, 0 failed (this was before the Docker image existed);
  - full suite with Docker: `03-full-pytest-windows-with-docker.txt`, **234 passed, 1 skipped (network), 1 xfailed (KL-1, as recorded)**, 0 failed, 406 s.
