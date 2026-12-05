# Intent synthesis: blockers

## IS-B1. Background job stopped for low memory (Fri 4 Dec, about 18:57 IST)
The development end-to-end run (`factory run --run-id dev2`) passed the 10-minute foreground limit, was moved to the
background, and Claude Code stopped it because the machine was low on memory. It was waiting at the time: free memory
was 2.8 to 2.9 GB, under the 3 GB this run requires before a Docker job. No process or container of this run survived.
Python processes of another session were running (a `factory generate` run) and were not touched.

State: `runs/dev2` has two coded intents (`intent-r1-01`, `intent-r1-03`) and no finished build. The command is
resumable: finished steps are kept.

Not restarted: Claude Code asks that a job stopped this way is started again only on request. To continue, start
Claude Code with `CLAUDE_CODE_DISABLE_BG_SHELL_PRESSURE_REAP=1` in its environment (or free memory) and say
"Resume Intent".

## IS-B2. `eval-intent` stopped for low memory (Fri 4 Dec, about 22:40)
Claude Code stopped the background command. Done: all 30 ideas and their verification, the portfolio, all code
attempts, and the builds of two intents (both ACCEPTED). The third build was in Harbor validation; its orphaned
verifier container (started by this run) was removed. Resume with the same command
(`factory run --repo click --ideas 30 --run-id eval-intent`): finished steps are kept. Not restarted until the user
asks. Starting Claude Code with `CLAUDE_CODE_DISABLE_BG_SHELL_PRESSURE_REAP=1` in its environment prevents this.

## IS-B3. `--replay eval-intent` stopped for low memory (Sat 5 Dec, about 00:52)
Claude Code stopped the background command during the first package's Harbor validation. Its orphaned verifier
container (started from this worktree) was removed. Proposals, verification, portfolio and code had replayed with no
difference (62 files). No package had been replayed. Not restarted until the user asks; the same command continues.

## IS-B4. `--replay eval-intent` stopped for low memory again (Sat 5 Dec, about 02:20)
Resumed at 01:40 when the user asked; stopped after three of five packages had been rebuilt and accepted. No container
or process was left. The same command continues with the other two. Not restarted until the user asks.
