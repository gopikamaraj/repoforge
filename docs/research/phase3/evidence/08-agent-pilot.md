# Stage 8: agent difficulty pilot. Skipped: no agent runner for the local model exists

The prompt runs this stage only if the hackathon already has an agent runner that works with the local model.

It has none:
- `repoforge task validate` (`src/repoforge/packaging/validate.py`) drives Harbor (`harbor run -p <task> -a <agent>`) only with its `oracle` and `nop` agents, which apply the reference patch or no patch.
- The hackathon's local-LLM flow (Step 3b/3c, `repoforge.drafting`, and `drafting/local_flow` on the main branch) drafts specs, tests and reference patches. It does not run a coding agent against a task.
- The hackathon's own CLAUDE.md still lists "decide whether to run a real agent" as open.

Building such a runner would mean wiring a Harbor agent to the local model, which is new infrastructure outside this phase's research packages. Stage 8 is therefore skipped, and nothing was run.
