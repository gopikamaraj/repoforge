# Step 3 generation runs

| Run | Run id | Chain | Seed | Result | Notes |
|---|---|---|---|---|---|
| 1 | `20261125T014250Z-generate-0d5916` | ollama,gemini (gemma4:26b) | 1 | 0/10 ACCEPTED | no Gemini fallback happened |
| 2 | `20261125T020056Z-generate-a43f24` | ollama,gemini | 2 | 0/10 ACCEPTED | no Gemini fallback happened |
| 3 (aborted) | `drafts/dev/20261125T020716Z-generate-3d589b-aborted-max-tokens` | gemini,ollama | 2 | stopped after 1 call | Gemini answer cut off by thinking tokens (MAX_TOKENS) |
| 3 | `20261125T021008Z-generate-f81179` | gemini,ollama (gemini-3.8-flash) | 2 | **2/9 ACCEPTED** (`format-test-result`, `missing-prerequisite-error`) | **Stopped on the owner's instruction** (Gemini cost) |
| 4 (first start) | `drafts/dev/20261125T051754Z-generate-caf886-superseded-parse-fallback` | as run 4 | 3 | stopped after a01 | restarted once unparseable code was made invalid output (so the claude-cli fallback triggers) |
| 4 | `20261125T052259Z-generate-2ab076` | spec, implement: claude-cli (opus); tests, adversary: ollama (best-of-3) then claude-cli | 3 | **1/2 ACCEPTED** (`pass-meta-key-factory`) | **Stopped on the owner's instruction** (Step 3b: local models only). a02's validation was allowed to finish; killed at 11:06:38 IST when a03 had only `brief.json`, before any call |

**Run 3 was stopped deliberately.** The owner asked for all Gemini use to stop. The a09 Harbor validation was in flight and was allowed to finish (ACCEPTED). The process was then killed at 10:44:25 IST, when a10 had written only `brief.json`, before any model call. That is why its console ends in `exit=127` and its report covers 9 attempts.

**Run 3's paid cost is understated.** Its report shows $2.0647, computed from reported usage only. The 13 calls that timed out or dropped were charged $0 at the time. See `../cost-reconciliation.md`: the upper bound is $3.90 at the configured price, and the owner's bill is more than about $5.30.
