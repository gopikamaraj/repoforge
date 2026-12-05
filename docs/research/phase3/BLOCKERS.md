# Phase 3 blockers

No stage was blocked by the budget, Docker or the model endpoint:
- **Budget:** 568 of 800 model calls used; 1 call failed with an infrastructure error (Stage 2, golden `duration` round 3) and was recorded as such.
- **Docker:** checks are in `evidence/docker-waits.log`. At 2 of 114 checks a container this session did not start was running (14:29Z `affectionate_liskov`; 15:02Z a `click-format-help-list` Harbor trial). Each time the session polled once, waited 2 minutes, and found the container gone. No container was touched.

Two stages were skipped because a condition set by the prompt was not met:

## S-1. Stage 5 (fresh blind batch B4): fewer than 5 fresh in-scope commits
Only 4 exist: e79c2b47 and 1cb86096 from Phase 2's reserve, and 9f0bcdf and b90faad after the pin. The prompt forms B4 only from at least 5, so nothing was replayed (`evidence/05-b4.md`). The 4 commits stay blind.

What would unblock it: more upstream commits in scope after the pin, or a decision to widen the scope rule.

## S-2. Stage 8 (agent difficulty pilot): no agent runner for the local model
`task validate` drives Harbor only with the `oracle` and `nop` agents. The hackathon's local-model flow drafts artefacts; it does not run a coding agent (`evidence/08-agent-pilot.md`). Building a runner is new infrastructure outside this phase's research packages.

What would unblock it: a Harbor agent wired to the local model, which is the hackathon's open item "decide whether to run a real agent".
