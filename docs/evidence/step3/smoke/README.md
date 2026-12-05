# Step 3 smoke tests (§0.3)

Each backend was called on its own, with no fallback. Records are in the `<run-id>/smoke/` folders, redacted. The URL, keys and Access pair never appear.

## Gemini model choice (2026-11-25)
- **The API's model list** (`GET v1beta/models`, a free endpoint) had 65 models; 49 of them support `generateContent`.
- **The official pages,** read on 2026-11-25. `ai.google.dev/gemini-api/docs/models` and `/pricing` redirect to `aistudio.google.com/docs/…`.
  - The models page labels only the Gemini 3.x Flash and Flash-Lite models **"Stable"**.
  - The Gemini 4 models (`gemini-4-carbon`, `-argon`, `-neon`, `-hydrogen`) have **no stability label**.
  - `gemini-2.5-pro` is **deprecated**.
- **Chosen: `gemini-3.8-flash`.** It is labelled "Stable", and the pricing page describes it as "Our most intelligent Flash model, engineered for long-horizon software engineering". It is the strongest stable model.
- **Price used:** the Standard paid tier, **$0.75 in and $3.75 out per 1M tokens** ("output price (including thinking tokens)"). This applies through 2026-12-31; from 2027-01-01 it is $1.50 / $7.50, after our deadline.
  - `REPOFORGE_GEMINI_PRICE_SOURCE` holds the URL and the date it was read.
  - The pricing page does not say whether structured output is supported, so the smoke call checked it directly.

## Results
| Run | Backend / model | Call | Wall | Tokens out | Validated | Notes |
|---|---|---|---|---|---|---|
| `20261125T005248Z-smoke-gemini-9672aa` | gemini / `gemini-3.8-flash` | JSON schema | 6.56 s | 165 (155 thinking) | yes, correct | cost $0.000646 (estimated from tokens) |
| `20261124T185706Z-smoke-ollama-e80db2` | ollama / `gemma4:12b`, think=false | JSON schema | 1.66 s | — | yes, correct | warm |
| same | same | long | 15.9 s | 2045 | 90 lines | |
| same | same | tunnel (>100 s) | 125.6 s | 16000 | — | 16001 chunks, max gap 0.56 s, no 524 |
| `20261125T005256Z-smoke-ollama-490baa` | ollama / `gemma4:26b`, think=false | JSON schema | 16.86 s | 21 | yes, correct | **cold**: 14.9 s was model load |
| same | same | long | 15.59 s | 1952 | 90 lines | first token after 7.7 s |
| `20261125T005343Z-smoke-ollama-22ce38` | ollama / `gemma4:26b`, think=false | JSON schema | **0.66 s** | 21 | yes, correct | warm |
| same | same | long | **9.41 s** | 1949 | 90 lines | warm, first token after 1.4 s |

## gemma4:26b compared with gemma4:12b
- **Both validate** the JSON-schema call, and both produce the 90-line long output.
- **Warm, 26b is faster:** 0.66 s against 1.66 s for the JSON call, and 9.4 s against 15.9 s for the ~2000-token call. Its name and the Gemini model list (`gemma-4-26b-a4b-it`) indicate a mixture-of-experts model with about 4B active parameters.
- **Size:** 25.2B parameters at Q4_K_M, 18.6 GB, digest `08ae7ec1…`. The 12b model is 7.6 GB.
- **Its first call is a 15 s cold load.**
- **Decision:** `REPOFORGE_OLLAMA_MODEL=gemma4:26b`.

The early runs `20261124T185541Z-smoke-ollama-a83e8b` used gemma4:12b with thinking left at its default (on). The long call spent all 2600 tokens thinking and returned nothing. That is why `REPOFORGE_OLLAMA_THINK=false` is now the default.

## Context window probe (2026-11-25, ADR-026)

`/api/show` reports a trained context of 262144 tokens for gemma4:26b. One short `/api/generate` call was made at each runtime `num_ctx`, and `/api/ps` was read straight after:

| num_ctx | Load + generate | Model size reported | In VRAM |
|---|---|---|---|
| 32768 | 1.6 s (already loaded) | 2.04 GiB | 100% |
| 65536 | 13.0 s (reload) | 2.29 GiB | 100% |

65536 keeps the model fully in VRAM, so it is the new default (`REPOFORGE_OLLAMA_NUM_CTX`). The sizes are as `/api/ps` reported them. Every call record now carries `meta.context`: `num_ctx`, prompt and output tokens, the estimate, and the fraction used.
