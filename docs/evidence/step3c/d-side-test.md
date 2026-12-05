# Step 3c Stage 3.4: D side test (coding model against gemma4:26b)

**What was run.**
- D inputs were replayed from the first recorded D prompt of two ideas in Step 3b's counted run (`drafts/20261125T153113Z-generate-0bb11d`):
  - a04 `format-help-list`, which was accepted in Step 3b;
  - a13 `secret-type`, which stopped at D in Step 3b.
- Both models ran the Step 3c D: a skeleton where it applies, best-of-3, up to 5 repairs from the best, and visible whitespace.
- The public cases ran in Docker against the pin.
- `qwen2.5-coder:32b` (on the primary server) was the only coding-specialised model of 20-35B installed; it ran with `num_ctx` 32768, its cap. Nothing was pulled.

| Cell | Model | Passed every public case | Calls | Minutes | Skeleton | Best first sample (public passed) | Patch lines | Last failure |
|---|---|---|---|---|---|---|---|---|
| a04 | `gemma4:26b` | **yes** | 4 | 0.6 | yes | 1/2 | 19 | - |
| a04 | `qwen2.5-coder:32b` | no | 8 | 2.7 | yes | rejected by checks | - | R2-normal-1: AssertionError: expected '- a long\n- item', got '- a long\n item' assert '- a long\n item' == '- a long\n- item' - a long - -  |
| a13 | `gemma4:26b` | no | 6 | 1.1 | no (a new class: edits mode) | rejected by checks | - | R1-normal-1: AttributeError: module 'click.termui' has no attribute 'SecretType'; R2-normal-1: AttributeError: module 'click.termui' has no  |
| a13 | `qwen2.5-coder:32b` | no | 6 | 17.6 | no (a new class: edits mode) | rejected by checks | - | R1-normal-1: AttributeError: module 'click.termui' has no attribute 'SecretType'; R2-normal-1: AttributeError: module 'click.termui' has no  |

**Decision: D stays on `gemma4:26b`** (`REPOFORGE_LOCAL_CODE_MODEL` is left unset).
- `gemma4:26b` passed a04 in 4 calls and 0.6 min. `qwen2.5-coder:32b` did not pass it in 8 calls and 2.7 min: it dropped the bullet on the wrapped line.
- Both failed a13. Neither ever added the new `SecretType` class to `termui.py`; both rewrote `prompt` only.
- `qwen2.5-coder:32b` was about 16 times slower on a13 (17.6 against 1.1 min), because it is only partly in VRAM.
- Two cells are a small sample. Even so, the coding model was never better, and it was much slower.

Call records: `drafts/dev/20261126T025221Z-d-side-test-gemma4_26b-a04`, `drafts/dev/20261126T025221Z-d-side-test-qwen2.5-coder_32b-a04`, `drafts/dev/20261126T025221Z-d-side-test-gemma4_26b-a13`, `drafts/dev/20261126T025221Z-d-side-test-qwen2.5-coder_32b-a13`.
