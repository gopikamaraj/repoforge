# RepoForge training pairs

Built by `repoforge export pairs` from committed files. Nothing here is a task or is counted.

## `task_pairs.jsonl`: one record per shipped task and wrong solution

Fields: `source, task_id, tier, counted, instruction, chosen` (the verified reference patch), `rejected` (a wrong
solution), `wrong_solution_id, rule_broken, description, failed_tests, chosen_reward, rejected_reward, evidence`
(the v1.6 Harbor validation the reward and failed tests come from).

| tier | records |
|---|---|
| deterministic | 24 |
| hybrid | 16 |
| model-led | 13 |
| reference | 7 |
| **total** | 60 (53 from the counted tasks) |

## `agent_pairs.jsonl`: one record per counted agent run

Fields: `source, run, task_id, tier, model, attempt, harness, label, patch, official_reward, feature_passed,
feature_total, regression_failed, failure_class`. `alternative_correct`: reward 1.0 under the task's tests.
`rejected`: anything less. Join to `task_pairs.jsonl` on `task_id` for the instruction and reference. Patches only:
no trajectories, no logs. An empty `patch` means the run changed nothing.

| tier | alternative_correct | rejected |
|---|---|---|
| deterministic | 5 | 10 |
| hybrid | 3 | 7 |
| model-led | 2 | 3 |
| **total** | 10 | 20 |

## Provenance

- Task pairs: `tasks/`, `contracts/`, `evidence/validation/*/v16/` of tag `v1.7.1-submission`.
- Agent pairs: `docs/research/agents/evidence/runs/` (counted runs only); harness: mini-swe-agent 2.4.6 under Harbor 0.25.0.
- Records dropped by the secret and path scan: 0

## Limits

- A rejected patch is wrong under these tests; `alternative_correct` means it passes them, not that it was reviewed.
- Some wrong solutions are broader than the one rule they target (for example option-example m1 and m2).

## Licence

The patches modify pallets/click and are derived from it: click is BSD-3-Clause (Copyright 2014 Pallets). The task
materials are published under BSD-3-Clause. Keep click's licence notice with any redistribution.
