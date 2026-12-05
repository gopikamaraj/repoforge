# Superseded: a partial Stage 0 run

This run was stopped by the session that started it, after 3 of its 5 attempts.

- Attempts 1–2 ran with only the docstring fix (SG2-D1): both re-chose round 1's spec exactly and were ACCEPTED.
- Attempt 3 and later ran while the Stage 2 code-rung changes (SG2-D9, D13–D15) were being edited. Pipeline steps import the current code, so those results mix code states.
  - Attempt 3 failed at `contract` ("fewer than 2 killed mutants"): its alter-transform mutant did not compile.
  - Re-running that step from its checkpoint diverged from the recorded prompts, which confirms the candidate lists had changed underneath it.

Stage 0 is re-run in full on the final Stage 2 code. That later run is the one reported; this one is kept as a record, and nothing in it was edited.
