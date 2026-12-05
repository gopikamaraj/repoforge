# Tier promotion — demo script

Everything below runs from the worktree root with no model endpoint and no network. Run times were measured on the development laptop (Windows 11) and are recorded in `evidence/05-demo-run.txt`.

**Story, in three beats:**
1. A local model drafted two tasks that Harbor accepted. They have the same behaviour (a wrapped, bulleted list), but no catalogue operation covers it, so both are **model-led**.
2. RepoForge builds an operation for that behaviour, calibrates it on one task, freezes it, and then tests it on the task held out from its design (the model that drafted the operation never saw it; PR-D5, PR-D6).
3. **The gate says FAIL**, because the frozen operation cannot express the held-out task's indent argument. Nothing is promoted on a 5/6.

## 1. Status of the promotion (1.1–2.4 s)
```
$ repoforge promote status
Promotion  g:text-layout:call  ->  op wrap_bulleted_list
------------------------------------------------------------------------------
Demand items
  calibration  task:step3c:format-help-list       model-led-task  verified
  held-out     task:step3b:format-help-list       model-led-task  verified
------------------------------------------------------------------------------
Gate          Result   Numbers
demand        PASS     2 items, 2 verified, score 10
operation     PASS     wrap_bulleted_list: laws+unit 11 passed, 0 failed
calibration   PASS     4/10 -> 10/10
held-out      FAIL     5/6, op unchanged: yes
hybrid task   skipped  Gate A failed: nothing promoted (BLOCKERS P2)
lean          PASS     laws 6/6 proved, cross-check 0 diffs on 2016
------------------------------------------------------------------------------
Gate A (model-led -> hybrid): FAIL   held-out misses: R2-interaction-1
Op frozen at 55ae2bc061bc   model calls 4/300 (gemma4:31b)
[exit 0, 1.13 s]
```

**What to point at:**
- the two verified demand items, one of them held out;
- calibration going from 4/10 to 10/10 after one fix;
- the held-out item at 5/6, with the operation unchanged;
- Lean: the operation's 6 laws are proved, and it agrees with Python on 2,016 inputs;
- 4 model calls in total.

## 2. Re-run Gate A from committed files (about 1.2 s; exit code 1 because the verdict is FAIL)
```
$ repoforge promote calibrate --group g:text-layout:call
Gate A  g:text-layout:call  op wrap_bulleted_list
  calibration  task:step3c:format-help-list       10/10  PASS  (before fixes 4/10)
  held-out     task:step3b:format-help-list       5/6  FAIL
      R2-interaction-1: expected '* line one\n*   line two'
                        got      '* line one\n*  line two'
  op unchanged since freeze (55ae2bc061bc): yes
  calibration PASS   held-out FAIL   VERDICT FAIL
[exit 1, 1.18 s]
```

The held-out task's continuation lines are the bullet followed by `indent` spaces, and here `indent=3`. The frozen operation can join texts but cannot repeat one a number of times, so this case is out of its reach. The gate refuses to change the operation after the freeze.

## 3. Optional: the Lean side (0.4 s cached build; cross-check 7.3 s)
```
cd lean && lake build RepoForgeIR.Laws.Wrap && cd ..
.venv/Scripts/python scripts/research/promote_lean_crosscheck.py --n 2000
{'inputs': 2016, 'case_inputs': 16, 'random_inputs': 2000, 'seed': 20261201, 'disagreements': 0}
```
A build from clean takes about 47 s, because it compiles the shared `Text` module.

## Files to show
- `docs/research/promote/evidence/01-demand.md`: the demand table and the deterministic choice.
- `src/repoforge/ir/extensions/wrap_bulleted_list/`: the operation. Its interface was drafted by the model; the code was written by hand.
- `promote/groups/g-text-layout-call.json`: the group, the frozen commit and the frozen digest.
- `docs/research/promote/evidence/03-gate-a.md`: every disagreement and its class.
