# Step 3b preflight (2026-11-25)

- **Branch:** `step3b-local-flow`, created from `step3-drafting` at `c06205d`.
- **Paid and remote backends stopped.**
  - Run 3 (Gemini) was stopped at 10:44:25 IST.
  - Run 4 (claude-cli spec and implement) was stopped at 11:06:38 IST, once its a02 Harbor validation had finished (ACCEPTED, `pass-meta-key-factory`), and before a03 made any call.
  - `.env` now has `REPOFORGE_DRAFTER=ollama`, the per-role overrides empty and `REPOFORGE_ALLOW_PAID_BACKENDS=false`. The Gemini key in `.env` is empty.
- **No paid calls since the stop.**
  - Checked over every call record in `drafts/`: there is no gemini or anthropic record started after 2026-11-25T05:14:25Z.
  - `drafts/paid-ledger.jsonl` has 59 lines; the last charge is the 05:20Z reconciliation adjustment.
- **`repoforge config check`:** exit 0, redacted output in `00-config-check.txt`.
  - The chain is `ollama` (gemma4:26b, reachable); gemini and anthropic were not contacted.
  - The tunnel URL appears only as a scheme plus a host hash.
- **Test suite** (`pytest tests`, before any Step 3b code): **335 passed, 1 skipped** (network test), **1 xfailed** (KL-1 forged report, documented).
- **Docker:** daemon 28.5.1 running.
- **Static import/attribute check:** already present since commit `7398051`.
  - `checks.unknown_names` covers test modules: `pkg.a.b` chains and `from pkg.x import y` must exist at the pin or be new in the contract, with a hint such as `click.shell_completion.shell_complete`.
  - `checks.owner_problems` covers spec owners.
  - The local flow adds the same check for patches (`reference.patch_import_problems`).

## Models (`ollama list` on the server; nothing pulled)

| Model | Trained context | `num_ctx` 65536 | In VRAM at 64k | Decision |
|---|---|---|---|---|
| gemma4:26b (25.2B MoE, Q4_K_M) | 262144 | honoured | 100% | **all steps** |
| qwen2.5-coder:32b (coding-specialised) | 32768 | **capped to 32768 by Ollama** | 79% (spills to CPU) | not used |

The step allows a coding-specialised model of similar size for D and F, but `qwen2.5-coder:32b` is not used, for two reasons:
- It cannot hold the required 64k context. Ollama silently capped it at 32k, which would defeat the overflow guard.
- It does not fit in VRAM.

The probe made one short `/api/generate` call per setting and then read `/api/ps`. The choice can be changed with `REPOFORGE_LOCAL_CODE_MODEL`.
