# Gemini cost reconciliation (2026-11-25)

**Trigger.** The project owner's Google billing showed more than ₹450 (about $5.30) for the last two Gemini runs. RepoForge's own records showed less. Gemini was stopped right away:
- run 3 was killed after its in-flight Harbor validation (a09) finished, before a10 made any call;
- `REPOFORGE_DRAFTER=ollama`;
- paid backends are now refused in code unless `REPOFORGE_ALLOW_PAID_BACKENDS=true`;
- the Gemini key is no longer set in `.env`.

## Every Gemini call on record

Counted from every call record (`drafts/**/<role>-<n>.json` and the smoke record). Failed and timed-out calls are included.

| Run | Calls | ok | invalid output (usage reported) | infra error (no usage reported) | Cost recorded at the time |
|---|---|---|---|---|---|
| smoke `20261125T005248Z-smoke-gemini-9672aa` | 1 | 1 | 0 | 0 | $0.0006 |
| run 3, first start (aborted, `drafts/dev/...-aborted-max-tokens`) | 1 | 0 | 1 | 0 | $0.0242 |
| run 3 `20261125T021008Z-generate-f81179` | 56 | 40 | 3 | 13 (12 timeouts at 300 s, 1 dropped connection) | $2.0647 |
| **Total** | **58** | 41 | 4 | 13 | **$2.0896** |

Tokens reported by the successful and invalid calls:
- input 147,286;
- output 527,601, of which **468,901 (89%) were thinking tokens**.

Thinking was already counted as output in the recorded cost.

By role, run 3: implement $0.77, spec $0.72, tests $0.47, adversary $0.11. One more fact about the failures: all 12 timeouts were implement calls except one spec call, on `gemini-3.8-flash` with thinking at its default level.

## Where the gap comes from

1. **Calls that failed without reporting usage were charged $0.**
   - 13 calls timed out or dropped. The client gave up after 300 s, but the server most likely finished generating and billed.
   - Each was then retried, doubling the exposure.
   - At the worst case (estimated input plus the full output budget of the role plus 24,000 thinking tokens), these 13 calls come to **$1.8151**.
   - So the upper bound at the configured price is **$3.9047**. That is the records-based ledger total.
2. **The price used may be lower than the rate actually billed.**
   - The runs used $0.75 in / $3.75 out per Mtok, read from the official pricing page on 2026-11-25 as the rate "valid through 2026-12-31".
   - If the account is billed the standard $1.50 / $7.50 instead, the same tokens cost about twice as much: recorded $4.18 plus worst case $3.63, so at most **$7.81**.
3. **Currency and tax.** The bill is in rupees, and Indian billing adds 18% GST. $3.90 × 1.18 is about $4.61 before any price difference.

The records cannot tell which of 2 and 3 (or both) explains the remaining part of the difference. The per-SKU lines in Cloud Billing would show it: the input, output and thinking token counts and their unit prices. Until then the ledger takes the bill as the floor. It holds a separate adjustment line of $1.3953 that brings the total to **$5.30**, labelled as coming from the billing statement.

## Budget logic, fixed (commit 7398051, ADR-027)

- **Thinking counts as output.** It already did (`candidatesTokenCount + thoughtsTokenCount`). This is now stated in the code and tested.
- **Worst case before every paid call.** The worst case is the estimated input plus the full output budget including the thinking allowance. It is checked against the per-attempt and total caps *before* the call, as before, and now also before every retry.
- **Failed calls charged at the worst case.** A paid call that fails or times out without reporting usage is charged that same worst case. The call record says so in `cost_basis`, because the provider may still bill it.
- **Cross-run ledger.** Every paid charge is appended to `drafts/paid-ledger.jsonl`, and the total cap counts every run in the ledger, not just the current one. Before this fix each run started its own budget at $0, so the $10 total was never enforced across runs.
- **Paid backends are off by default** (`REPOFORGE_ALLOW_PAID_BACKENDS=false`). `make_backend` refuses gemini and anthropic, and `repoforge config check` no longer contacts them.

## What replaces Gemini

The `claude-cli` backend: headless Claude Code on the owner's subscription, with no per-token billing. It drafts the spec and implementer roles. Ollama (gemma4:26b, best-of-3) keeps the test-writer and adversary roles, with claude-cli as fallback.

`claude-cli` reports a `total_cost_usd`. It is recorded as `notional_cost_usd` and never counted as spend.
