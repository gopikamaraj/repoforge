Local-check pass: the attempt got past the code checks that judge the role's output (spec: brief, novelty, leaks; tests: static checks and the nop run; implement: edits apply, the package imports, the reference passes its own tests and the repository suite; adversary: at least 2 wrong patches caught). Candidates: best-of-N drafts checked (passing all checks / drafted). ACCEPTED: the attempt's final verdict from Harbor validation.

| Run | Role | Served by | Reached | Local-check pass | Pass without repair | Candidates ok / drafted | Calls | ACCEPTED |
|---|---|---|---|---|---|---|---|---|
| run 4 (claude-cli spec+implement, ollama tests+adversary) | spec | claude-cli | 2 | 2/2 (100%) | 2/2 (100%) | 2/2 (100%) | 2 | 1/2 (50%) |
| run 4 (claude-cli spec+implement, ollama tests+adversary) | tests | ollama | 2 | 1/2 (50%) | 0/2 (0%) | 0/9 (0%) | 11 | 1/2 (50%) |
| run 4 (claude-cli spec+implement, ollama tests+adversary) | implement | claude-cli | 2 | 2/2 (100%) | 1/2 (50%) | 0/2 (0%) | 3 | 1/2 (50%) |
| run 4 (claude-cli spec+implement, ollama tests+adversary) | adversary | ollama | 2 | 1/2 (50%) | 1/2 (50%) | 2/3 (67%) | 3 | 1/2 (50%) |
