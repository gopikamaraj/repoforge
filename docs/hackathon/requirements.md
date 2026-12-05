# Innodata AI Hackathon — Coding Task Factory: requirements capture

Read from the public event page, the logged-in Team Dashboard (Roadmap, Resources, Challenges, Announcements, Interactions, Submissions form), the T&C, the "Submission Repo Summary" sheet and the "IDEA SUBMISSION" deck template, on 2026-11-24. The original sheet and template are in `hackathon-inputs/` in the bundle.

## Hard requirements (Team Dashboard → Resources / Submission instructions)
- "Teams must clone **one of three designated repositories** (pallets, zod, or jsoncpp) **at a verified baseline commit** to engineer an automated task-generation pipeline using **Harbor v0.25.x**. Every generated containerized task package must conform to Harbor's standardized architecture."
- Repository list "to be used for submission (Compulsory)": github.com/pallets/click, github.com/colinhacks/zod, github.com/open-source-parsers/jsoncpp.

## Submission Repo Summary sheet (the "detailed report")
- **Base codebase:** clone one of the three repos and check out "a baseline commit". The sheet does **not** list specific commits.
  - pallets (Python / pytest)
  - zod (TypeScript / vitest)
  - jsoncpp (C++ / CMake / ctest)
- **Runtime:** Harbor v0.25.x, run locally; containerised via environment/Dockerfile; configured via task.toml.
- **Package layout:**
  - instruction.md (feature requirements)
  - solution/ (working reference patch/diff)
  - tests/ (feature + regression suite)
  - environment/Dockerfile and task.toml
- **Validation for every package:**
  - Baseline (unmodified repo): existing tests PASS.
  - **Oracle run** (with the reference solution): new tests PASS.
  - **Nop run** (without the solution): new tests FAIL.
- **Packaging:** a clean bundle of the factory source, sample task packages, setup guide (README with step-by-step setup and run commands) and validation logs. No secrets or heavy build caches. **Disclose reused components and manual edits.**
- **Mandatory deliverables, submitted together:**
  - runnable factory source and setup instructions
  - sample generated task packages tagged to their starting commit
  - automated validation evidence (oracle and nop run logs)
  - technical explanation and walkthrough demo / deck

  "Evaluators assess the working pipeline rather than a static benchmark."
- **Before final submit:** verify all links, permissions and ZIP integrity.
- **Deadline:** the sheet says 6 Dec 2026, **11:59 PM IST**, but the portal says **11:55 PM IST**. Treat 11:55 as the real cutoff.

## Deck template ("Innodata | IDEA SUBMISSION", 11 slides, 16:9, mandatory)
1. Title: Team Name, Team Leader Name, Problem Statement.
2. Brief about the Idea.
3. Opportunity: how it differs, how it solves the problem, the USP.
4. List of features (visuals encouraged).
5. Process flow or use-case diagram.
6. Wireframes or mock diagrams (optional).
7. Architecture diagram.
8. Technologies used.
9. Estimated implementation cost (optional).
10. "Add as per the requirements of the hackathon".
11. Thank you.

- The slides come pre-filled with **generic sample text covering both tracks**. Replace all of it.
- The sample text mentions "**Claude Code API**", "**organizer-provided Claude Code subscriptions**, event model API credits" and "pytest or Harbor framework". This hints that the organisers provide Claude Code access. Confirm.
- A PDF export is about 0.5 MB, well within the 5 MB limit.

## Dates (IST)
- Prototype submission closes **Sun 6 Dec 2026, 11:55 PM IST**.
- Explainer session: Thu 19 Nov (recording: https://www.youtube.com/watch?v=X6lTYulY04M).
- AMA: 2 Dec.
- Evaluation: 7–14 Dec. Screening result: 14 Dec. Mentor connect: 15 Dec. Demo day: 20 Dec, New Delhi. Finale: 23 Dec.

## Communication
- Only Hack2skill's general Discord server is linked: https://discord.com/invite/KMKtbxBJpW. No event-specific channel was found.
- T&C: team members must stay active on the communication platforms and the dashboard, or risk disqualification.

## Submission form fields (all required)
- Challenge (Coding Task Factory)
- Prototype brief (≤1024 chars)
- Technology stack (≤1024 chars)
- **Public GitHub repository link**
- **Demo video link**
- **Solution deck as PDF, ≤5 MB**

The form has an "AI Evaluation Score" panel, which suggests an AI pre-screen. Provide both a public repo and a release ZIP.

## Judging (indicative weights)
- **25% working implementation and repeatability:** "runs end to end on the supplied repository and generalises beyond one hand-prepared example".
- **25% validity:** "tasks are solvable; reference implementations pass; feature tests detect missing or wrong behaviour; regression checks protect existing functionality".
- **20% meaningful variation:** "differ in behaviour, rules or interactions, not just wording or names".
- **15% originality and engineering judgement:** "design choices, sensible scope, responsible use of resources and honest statement of limitations".
- **15% impact and communication:** "value for evaluating AI coding systems; clarity of the demo".

## Rules and FAQ
- Solo entries allowed; team size 1–4; 18+; one track only.
- Any language. "Organiser-provided model API access" plus AI credits for finalists, within usage limits.
- Open-source libraries and frameworks are allowed: state which components were reused.
- No API keys, passwords or credentials in the submission.
- A CLI or lightweight app is enough; no special hardware is expected.
- IP: the organiser gets a 6-month right of first refusal on an exclusive licence, plus a perpetual, non-exclusive licence to publicise the entry. The entry must not infringe third-party IP.
- Theme: "tests that AI models can't shortcut"; "Measure how frontier AI models really perform".

## Harbor task format (from Harbor docs)
- Package files: `task.toml`, `instruction.md`, `environment/Dockerfile`, `tests/test.sh` (writes `/logs/verifier/reward.txt` or `reward.json`), and `solution/solve.sh` (oracle).
- `tests/` is uploaded after the agent runs.
- `[verifier] environment_mode = "separate"` runs verification in a fresh container; the agent's work is passed through declared `artifacts`.
- Built-in agents include `oracle` and `nop`. The oracle must score 1.0.

## Open questions for the organisers
1. Is any baseline commit acceptable, or is there a specific "verified" one?
2. Is exactly Harbor 0.25.x required, and which task.toml schema version?
3. How do participants get the "organiser-provided model API access" and the "Claude Code subscriptions" mentioned in the deck template?
4. Is there an event-specific Discord or other channel?
5. Deadline: 11:55 PM (portal) or 11:59 PM (sheet)?
6. The sheet asks for a ZIP and the form asks for a GitHub link: is the repo enough?
