# Innodata explainer session (19 Nov 2026), Track 1 notes

Source: https://www.youtube.com/watch?v=X6lTYulY04M (47 min). Notes are taken from YouTube's auto-transcript, so names and some words may be garbled. Timestamps are approximate.

## What a task is
- [6:36] A task can be **a change to a feature, a new feature, or a bug fix**. It must be clear, solvable, and reliably testable.
- [7:38] Task anatomy has three parts: **requirements**, **reference code**, and **tests/evidence**. Together these are a "task package". One repo should yield **multiple tasks**.
- [35:26–37:34] The package is SWE-bench style: a toml describing the repository plus its version, an **instruction markdown file**, the reference code as a **patch diff in `solution/`**, and tests.

## The factory, not the tasks
- [6:36] "It has to be **reusable** because … we want to be able to **switch to different repository**." "**This is not about generating the task but about the factory**."
- [44:42] "SWE-bench does not equate to a factory … the factory is the one we are after". They want something **novel** that makes the factory more effective.

## Validation they expect
- [14:56] There is a matrix:
  1. the original repo works before any change;
  2. with the implementation, the tests pass;
  3. with the feature removed, the feature tests **fail**.
- [8:38] The live demo must show the evidence, and judges check it.
- [38:36–40:40] Reference code **may be AI-generated**, but "there has to be a proof" that it really works. An AI validator agent is acceptable.

## Judging remarks beyond the published text
- [25:43] Repeatable is "the keyword". Don't hard-code. Declare any manual changes and give the reason.
- [17:10] A "Black Friday" marquee vs a "Christmas" marquee is acceptable but **not meaningful** variation. [26:44–27:48] "**Plan the real variation** … very critical … a common challenge … when it comes to having a factory". Explain the variation strategy in the demo.
- [18:11] Originality: "different **guards, checkpoints** … within your pipeline".
- [43:42] Security-related tasks: no ruling yet. Guardrails where risk exists are "a very good plus".
- [12:49–13:53] Value framing: benchmarking models, choosing the right AI, **training data for coding agents**, tracking AI system quality.

## Background they pointed to
- SWE-bench (Princeton 2023), SWE-bench Verified (~500 human-checked tasks, with OpenAI), LiveCodeBench (Berkeley). The stated motivation is **training-data contamination** biasing public benchmarks.

## Logistics
- Team size 1–4; solos can submit.
- The PPT template is **mandatory**.
- Any language is allowed; explain why. No mandatory tools or models.
- Deliverables: source code, documentation, working prototype, and demo.
