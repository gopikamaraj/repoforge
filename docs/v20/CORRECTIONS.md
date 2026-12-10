# World corrections

A correction never rewrites history. It is a new world version, made by `repoforge world correct` from a spec kept in
`runs/world/<id>/correction.json`, with no model and no network. It replays byte for byte (`--mode replay`).

## C1: provenance and wrong discovery finds (world version 15, parent 14)
Spec: `docs/v20/evidence/correction-C1.json`. Decided by the owner on 9 Dec 2026.

- **Provenance.** These items were recorded as "person", but the owner entered none of them. They are now labelled
  "Claude Code session (at the owner's request)":
  - the peers CLI11 and cxxopts (s33-peers) and jackson-databind, jsoncons and yyjson (s36-a..d), which the session
    chose because the v2.0 prompt named none;
  - the 2 "human-entered" capabilities of s36-d, which the session wrote from the libraries' docs;
  - the decisions of the review runs `s32-new-yaml-b-r1`, `s32-new-yaml-b-r2` and `retry-on-v11-b-r1`. That covers
    18 approved capabilities, which now say the model's separate check did not support them, and 96 absence rows in
    the click, jsoncpp and zod fits.
- **Removed:**

  | library | reason |
  |---|---|
  | `sharkdp/bat` | not a library (discovery limit) |
  | `sharkdp/fd` | not a library (discovery limit) |
  | `nextlevelbuilder/ui-ux-pro-max-skill` | not a library (discovery limit) |
  | `redisson/redisson` | wrong domain (discovery limit): a Redis client in JSON |
  | `KenKundert/nestedtext` | wrong domain (discovery limit): its own format in YAML |

  Also removed: the 7 capabilities only nestedtext had, and 7 evidence entries. Each removed entry is kept in
  `provenance.removed` with its reason. `google/flatbuffers` was kept at the owner's choice.
- **Unchanged:** the gaps (click 26, jsoncpp 27, zod 25) and every original run record. The runs replay identically
  (s33-peers, s36-a..d, the three review runs, correction-C1).

## C2: the verified_by wording C1 left (world version 16, parent 15)
Spec: `docs/v20/evidence/correction-C2.json`. Asked for by the owner on 10 Dec 2026.

- **What was wrong.** C1 changed `proposed_by` on the two capabilities of s36-d's human input, "Accept a trailing comma
  when reading JSON" (yyjson) and "Ignore unknown properties when deserializing" (jackson-databind), but left their
  `verified_by` as "code (verbatim quote) + person (entered with its source)". The owner entered neither: the Claude
  Code session wrote both from the libraries' docs (C1 above, V20-D33). C1's test checked only for values that begin
  with "person", so it missed this one.
- **Now:** "code (verbatim quote); entered by Claude Code session (at the owner's request)". The code check of the
  verbatim quote stands. A new spec operation, `set_verified_by`, replaces the text only if it is exactly the old text.
- **Changed:** `graph/provenance.json` only; nothing else differs between versions 15 and 16. No capability now
  mentions a person.
- **Replay:** `repoforge world correct --run-id correction-C2 --mode replay`: 139 files identical. `correction-C1`
  still replays identically with the new code.
- **The source of the wording is fixed (V20-D34):** new runs record who typed their human input.

## C3: the audit log's wording of the session's reviews (no new world version)
Spec: `docs/v20/evidence/correction-C3.json`. Asked for by the owner on 10 Dec 2026, after the acceptance test of the
preview (finding A5b).

- **What was wrong.** `repoforge world review` without `--by` logged every decision as "approved by a person",
  "rejected by a person" or "verdict stated by a person". The reviews of s32-new-yaml-b-r1, s32-new-yaml-b-r2 and
  retry-on-v11-b-r1 (9 Dec, `session: cli`) were run from the command line by the Claude Code session at the owner's
  request. C1 corrected the provenance of what they accepted; the audit log kept the wording, and the Versions page
  showed it.
- **The 233 entries:** 120 "approved by a person", 96 "rejected by a person", 17 "verdict stated by a person"
  (s32-new-yaml-b-r1 113, s32-new-yaml-b-r2 113, retry-on-v11-b-r1 7). No other audit line says "by a person".
- **Now:** "by Claude Code session (at the owner's request)". No audit line was edited: the log is append-only. The
  Versions page renders the log through the audit corrections (`repoforge.world.audit_view`), marks each corrected
  row "C3", and the API keeps the original wording in `original_reason`. One appended audit line records C3
  (`action: correction`, `entries: 233`).
- **Unchanged:** every world version (ACTIVE stays 17) and the runs' own step records (`06-review.json` still says
  `decided_by: person`, as every original run record stays; C1 already corrected what reached the graph).
- **Replay:** `repoforge world correct --run-id correction-C3 --mode replay` selects the same 233 lines.
- **The source of the wording is fixed:** `world review` from the command line now records "Claude Code session (at
  the owner's request)" unless `--by person` is given; the UI passes `--by person`. Peers named on the command line
  (`world update`/`world experiment --peers`) follow the same `--entered-by` rule as human input (V20-D34); the UI
  passes `--entered-by person`.

## argc: reviewed and kept (10 Dec 2026)
The acceptance test flagged `sigoden/argc` (a Bash CLI framework written in Rust) as a doubtful library. Its 7
capabilities, each with argc as its only peer, quote argc's own docs (compgen.md, export-formats.md, variables.md at
55afc5f7). The owner chose to keep it: they are argument-parsing behaviour with verbatim quotes. No correction C4.
